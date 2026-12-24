/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import "../../../../-shared/__tests__/setup";

import { outputQueries } from "@/queries/outputs/queries";
import { taskQueries } from "@/queries/tasks/queries";
import matrixFilters from "@/redux/ducks/matrixFilters";
import {
  getGemsViewMatrix,
  getGemsViews,
  materializeGemsViews,
} from "@/services/api/studies/outputs/gemsViews";
import type {
  GemsViewMatrix,
  GemsViewsState,
} from "@/services/api/studies/outputs/gemsViews/types";
import { getTask } from "@/services/api/tasks";
import { TaskStatus } from "@/services/api/tasks/constants";
import { taskSchema } from "@/services/api/tasks/schemas";
import type { Task } from "@/services/api/tasks/types";
import { createQueryClient, createQueryWrapper, deferred } from "@/tests/queryUtils";
import { CompactSelection, type DataEditorProps } from "@glideapps/glide-data-grid";
import { configureStore } from "@reduxjs/toolkit";
import { RouterProvider } from "@tanstack/react-router";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError } from "axios";
import { Provider } from "react-redux";
import { ZodError } from "zod";
import {
  createOutputTestRouter,
  preloadOutputViewer,
} from "../../../../-shared/__tests__/createOutputTestRouter";
import { output } from "../../../../-shared/__tests__/fixtures";

vi.mock("@/services/api/studies/outputs/gemsViews");
vi.mock("@/services/api/tasks");
vi.mock("@/services/api/studies/outputs/rawFiles", () => ({
  getOutputFilesTree: vi.fn().mockResolvedValue({ files: [], directories: [] }),
  getOutputFileContent: vi.fn(),
}));

let editor: DataEditorProps;

vi.mock("@glideapps/glide-data-grid", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@glideapps/glide-data-grid")>()),
  DataEditor: (props: DataEditorProps) => {
    editor = props;

    return null;
  },
}));

const outputParams = { studyId: "study", outputId: output.id };
const outputPath = `/studies/${outputParams.studyId}/explore/outputs/${output.id}`;
const metadata = outputQueries.gemsViews(outputParams);
const completedTask = taskSchema.parse({
  id: "task",
  name: "Prepare views",
  creationDateUtc: "2026-01-01",
  status: TaskStatus.Completed,
});
const inProgress: GemsViewsState = { status: "IN_PROGRESS", taskId: completedTask.id };
const annual = { id: "annual_all_scenario", scenario: true, timeGranularity: "year" } as const;
const hourly = { id: "hourly_per_scenario", scenario: false, timeGranularity: "hour" } as const;
const emptyMatrix: GemsViewMatrix = {
  index: { startDate: null, steps: 0, timeGranularity: "year", stepSize: 1 },
  columns: [],
  data: [],
};
const area = {
  metricsLocation: [{ id: "area1_node" }, { id: "area2_node" }],
  aggregationPatterns: [annual, hourly],
};
const ready: GemsViewsState = {
  status: "READY",
  views: [
    {
      taxonomy: "balance",
      viewIds: {
        view_area: area,
        view_storage: { ...area, metricsLocation: [{ id: "area3_node" }] },
      },
    },
    {
      taxonomy: "link",
      viewIds: {
        view_link: { metricsLocation: [{ id: "area1_area2_link" }], aggregationPatterns: [annual] },
      },
    },
  ],
};

function requestError(status: number, description: string) {
  return Object.assign(new AxiosError(`Request failed with status code ${status}`), {
    response: { status, data: { description } },
  });
}

// Waits for the Files view, using the Matrix link that only shows there.
// The files content is not checked: it belongs to `FileExplorer` and is not tested here.
function findFilesView() {
  return screen.findByRole("link", { name: "global.matrix" });
}

function openWorkspace(href = outputPath, nbYears = 2) {
  const client = createQueryClient();
  const user = userEvent.setup();

  // The shared test client disables retries. Exercise the matrix override against a retrying client.
  client.setQueryDefaults([...metadata.queryKey, "matrix"], { retry: 1, retryDelay: 0 });
  client.setQueryData(outputQueries.list(outputParams.studyId).queryKey, [{ ...output, nbYears }]);

  const router = createOutputTestRouter(href);
  const store = configureStore({ reducer: { matrixFilters } });
  const { unmount } = render(
    <Provider store={store}>
      <RouterProvider router={router} />
    </Provider>,
    { wrapper: createQueryWrapper(client) },
  );

  async function chooseOption(field: HTMLElement, name: string) {
    await user.click(field);
    await user.click(screen.getByRole("option", { name }));
  }

  return { client, user, chooseOption, router, unmount };
}

beforeAll(preloadOutputViewer);

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getGemsViewMatrix).mockResolvedValue(emptyMatrix);
  vi.mocked(getGemsViews).mockResolvedValue(ready);
});

test("opening Files cancels the pending metadata read and returning loads Results", async () => {
  const pending = deferred<GemsViewsState>();
  vi.mocked(getGemsViews).mockReturnValueOnce(pending.promise);
  const { user } = openWorkspace();

  await user.click(await screen.findByRole("link", { name: "global.files" }));
  const back = await screen.findByRole("link", { name: "global.matrix" });
  const [, signal] = vi.mocked(getGemsViews).mock.calls[0];

  expect(signal?.aborted).toBe(true);

  await user.click(back);

  expect(await screen.findByRole("navigation")).toBeVisible();
});

test.each([
  { studyId: "another-study", outputId: output.id },
  { studyId: outputParams.studyId, outputId: "next" },
])(
  "leaving Files for $studyId/$outputId clears the previous preparation failure",
  async (params) => {
    vi.mocked(getGemsViews)
      .mockResolvedValueOnce(inProgress)
      .mockResolvedValue({ status: "NOT_FOUND" });
    vi.mocked(getTask).mockResolvedValue({ ...completedTask, status: TaskStatus.Failed });
    const { client, user, router } = openWorkspace();
    client.setQueryData(outputQueries.list(params.studyId).queryKey, [
      output,
      { ...output, id: "next" },
    ]);

    await screen.findByRole("button", { name: "global.retry" });
    await user.click(screen.getByRole("link", { name: "global.files" }));
    await findFilesView();
    await act(() => router.navigate({ to: "/studies/$studyId/explore/outputs/$outputId", params }));

    expect(await screen.findByRole("button", { name: "study.outputs.gems.prepare" })).toBeVisible();
  },
);

test("keeps the selection if metadata refresh fails on return from Files", async () => {
  const { client, user, chooseOption, router } = openWorkspace();

  await user.click(await screen.findByRole("button", { name: "area2_node" }));
  await chooseOption(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
    hourly.id,
  );

  await user.click(screen.getByRole("link", { name: "global.files" }));

  expect(await findFilesView()).toBeVisible();
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();

  vi.mocked(getGemsViews).mockRejectedValueOnce(requestError(400, "Output is archived"));
  await act(() => client.invalidateQueries(metadata));
  act(() => router.history.back());

  const alert = await screen.findByRole("alert");

  expect(alert).toHaveTextContent("Output is archived");
  expect(screen.getByRole("button", { name: "area2_node" })).toHaveAttribute("aria-current");
  expect(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
  ).toHaveTextContent(hourly.id);

  await user.click(within(alert).getByRole("button", { name: "global.retry" }));
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());

  act(() => router.history.forward());

  expect(await findFilesView()).toBeVisible();
});

test("opens a copied Files URL with its result selection intact", async () => {
  const { user, chooseOption, router, unmount } = openWorkspace();

  await user.click(await screen.findByRole("button", { name: "area2_node" }));
  await chooseOption(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
    hourly.id,
  );
  const year = screen.getByRole("spinbutton", { name: "study.outputs.gems.mcYear" });

  await user.clear(year);
  await user.type(year, "2{Enter}");
  await user.click(screen.getByRole("link", { name: "global.files" }));
  await findFilesView();

  const copiedUrl = router.history.location.href;

  expect(router.state.location.pathname).toBe(`${outputPath}/files`);
  expect(router.state.location.search).toEqual({
    category: "balance",
    view: "view_area",
    location: "area2_node",
    aggregation: hourly.id,
    mcYear: 2,
  });

  unmount();

  vi.mocked(getGemsViews).mockClear();
  vi.mocked(getGemsViewMatrix).mockClear();
  const reopened = openWorkspace(copiedUrl);
  const back = await screen.findByRole("link", { name: "global.matrix" });

  expect(back).not.toHaveAttribute("aria-current");
  expect(getGemsViews).not.toHaveBeenCalled();
  expect(getGemsViewMatrix).not.toHaveBeenCalled();

  await reopened.user.click(back);

  expect(await screen.findByRole("button", { name: "area2_node" })).toHaveAttribute("aria-current");
  expect(reopened.router.state.location.pathname).toBe(outputPath);
  expect(getGemsViewMatrix).toHaveBeenLastCalledWith(
    {
      ...outputParams,
      viewId: "view_area",
      metricLocation: "area2_node",
      timeGranularity: "hour",
      mcYear: 2,
    },
    expect.any(AbortSignal),
  );
  expect(screen.getByRole("combobox", { name: "study.outputs.category" })).toHaveValue("balance");
  expect(screen.getByRole("combobox", { name: "study.outputs.gems.view" })).toHaveTextContent(
    "view_area",
  );
  expect(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
  ).toHaveTextContent(hourly.id);
});

test("restores dependent selections through history and replaces them when metadata changes", async () => {
  const { client, chooseOption, router } = openWorkspace();
  const nav = await screen.findByRole("navigation");
  const category = within(nav).getByRole("combobox", { name: "study.outputs.category" });
  const view = screen.getByRole("combobox", { name: "study.outputs.gems.view" });
  const aggregation = screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" });

  await chooseOption(aggregation, hourly.id);
  await chooseOption(view, "view_storage");

  expect(screen.getByRole("button", { name: "area3_node" })).toHaveAttribute("aria-current");
  expect(aggregation).toHaveTextContent(hourly.id);

  await chooseOption(category, "link");

  expect(view).toHaveTextContent("view_link");
  expect(aggregation).toHaveTextContent(annual.id);
  expect(within(nav).getByRole("button", { name: "area1_area2_link" })).toHaveAttribute(
    "aria-current",
  );

  act(() => router.history.back());
  expect(await screen.findByRole("button", { name: "area3_node" })).toHaveAttribute("aria-current");
  expect(aggregation).toHaveTextContent(hourly.id);
  act(() => router.history.forward());
  expect(await screen.findByRole("button", { name: "area1_area2_link" })).toHaveAttribute(
    "aria-current",
  );

  const historyLength = router.history.length;
  act(() => client.setQueryData(metadata.queryKey, { ...ready, views: ready.views.slice(0, 1) }));

  expect(await screen.findByRole("button", { name: "area1_node" })).toHaveAttribute("aria-current");
  expect(category).toHaveValue("balance");
  expect(screen.queryByRole("spinbutton", { name: "study.outputs.gems.mcYear" })).toBeNull();
  await waitFor(() =>
    expect(router.state.location.search).toEqual({
      category: "balance",
      view: "view_area",
      location: "area1_node",
      aggregation: annual.id,
    }),
  );
  expect(router.history.length).toBe(historyLength);
});

test("debounces year edits without losing focus or overriding Back and Forward", async () => {
  const { router, user } = openWorkspace(`${outputPath}?aggregation=${hourly.id}&mcYear=4`, 12);
  const year = await screen.findByRole("spinbutton");
  const historyLength = router.history.length;

  await user.clear(year);
  await user.type(year, "23{Enter}");

  expect(year).toHaveValue(4);
  expect(router.history.length).toBe(historyLength);

  await user.clear(year);
  await user.type(year, "12");

  expect(router.state.location.search.mcYear).toBe(4);

  await waitFor(() => expect(router.state.location.search.mcYear).toBe(12));

  expect(year).toHaveFocus();
  expect(router.history.length).toBe(historyLength + 1);
  expect(vi.mocked(getGemsViewMatrix).mock.calls.map(([params]) => params.mcYear)).toEqual([4, 12]);

  await user.clear(year);
  await user.type(year, "7");
  act(() => router.history.back());
  await waitFor(() => expect(year).toHaveValue(4));

  // Enter must not replay the pending edit and overwrite the Forward entry.
  await user.keyboard("{Enter}");

  expect(router.state.location.search.mcYear).toBe(4);

  act(() => router.history.forward());
  await waitFor(() => expect(year).toHaveValue(12));

  expect(year).toHaveFocus();
});

test("Back restores a hidden location and its year after a pending edit", async () => {
  const { user, router } = openWorkspace(`${outputPath}?aggregation=${hourly.id}`);
  const nav = await screen.findByRole("navigation");
  const year = await screen.findByRole("spinbutton");
  const historyLength = router.history.length;

  await user.type(within(nav).getByRole("searchbox"), "area2");
  await user.clear(year);
  await user.type(year, "2");
  await user.click(within(nav).getByRole("button", { name: "area2_node" }));

  const secondAreaYear = screen.getByRole("spinbutton");

  // Clicking another location must discard the draft without adding a year to history.
  expect(router.history.length).toBe(historyLength + 1);
  expect(router.state.location.search).toMatchObject({ location: "area2_node", mcYear: 1 });
  expect(secondAreaYear).toHaveValue(1);

  await user.clear(secondAreaYear);

  expect(secondAreaYear).toHaveValue(null);

  act(() => router.history.back());
  await waitFor(() => expect(router.state.location.search.location).toBe("area1_node"));
  await user.tab();

  expect(screen.getByRole("heading", { name: output.name })).toBeVisible();
  expect(screen.getByRole("spinbutton")).toHaveValue(1);
  expect(router.state.location.search).toMatchObject({ location: "area1_node", mcYear: 1 });
});

test.each([
  { key: "Enter", keepsFocus: true },
  { key: "Tab", keepsFocus: false },
])(
  "$key applies the year immediately and filters stay disabled until its matrix is ready",
  async ({ key, keepsFocus }) => {
    const request = deferred<GemsViewMatrix>();
    const matrix: GemsViewMatrix = {
      index: { startDate: "2026-01-01T00:00:00", steps: 1, timeGranularity: "hour", stepSize: 1 },
      columns: [["LOAD", "MWh", ""]],
      data: [[12]],
    };
    vi.mocked(getGemsViewMatrix).mockResolvedValueOnce(matrix).mockReturnValueOnce(request.promise);
    const { user, router } = openWorkspace(`${outputPath}?aggregation=${hourly.id}`);
    const year = await screen.findByRole("spinbutton");
    const filter = screen.getByRole("button", { name: "matrix.filter.filterData" });

    await waitFor(() => expect(filter).toBeEnabled());

    await user.clear(year);
    await user.type(year, "2");

    expect(filter).toBeDisabled();
    expect(router.state.location.search.mcYear).toBe(1);

    await user.keyboard(`{${key}}`);

    expect(router.state.location.search.mcYear).toBe(2);
    expect(await screen.findByRole("progressbar")).toBeVisible();
    expect(filter).toBeDisabled();

    expect(document.activeElement === year).toBe(keepsFocus);

    await act(() => request.resolve(matrix));
    await waitFor(() => expect(filter).toBeEnabled());

    await user.click(filter);

    expect(await screen.findByRole("button", { name: "matrix.filter.inactive" })).toBeVisible();
  },
);

test.each([400, 422, 500, 503])(
  "shows a matrix error (%i) until the user retries",
  async (status) => {
    vi.mocked(getGemsViewMatrix).mockRejectedValueOnce(
      requestError(status, "Cannot read this matrix"),
    );
    const { user } = openWorkspace();

    expect(await screen.findByText("Cannot read this matrix")).toBeVisible();

    await user.click(screen.getByRole("button", { name: "global.retry" }));

    expect(await screen.findByText("global.noData")).toBeVisible();
  },
);

test("translates matrix validation errors on initial load and refresh", async () => {
  const error = new ZodError([]);
  vi.mocked(getGemsViewMatrix).mockRejectedValueOnce(error);
  const { client, user } = openWorkspace();

  expect(await screen.findByText("study.outputs.gems.invalidMatrix")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "global.retry" }));
  await screen.findByText("global.noData");
  vi.mocked(getGemsViewMatrix).mockRejectedValueOnce(error);
  await act(() => client.invalidateQueries(metadata));

  expect(await screen.findByRole("alert")).toHaveTextContent("study.outputs.gems.invalidMatrix");
});

test("clearing the last statistic hides the metrics until the filters are reset", async () => {
  vi.mocked(getGemsViewMatrix).mockResolvedValue({
    index: { startDate: "2026-01-01T00:00:00", steps: 1, timeGranularity: "year", stepSize: 1 },
    columns: [["LOAD", "MWh", "exp"]],
    data: [[12]],
  });
  const { user } = openWorkspace();
  const exp = await screen.findByRole("checkbox", { name: "exp" });
  const searchLabel = "study.outputs.gems.searchMetrics";

  await user.click(screen.getByRole("button", { name: searchLabel }));
  await user.keyboard("load");
  await user.click(exp);

  expect(screen.getByRole("combobox", { name: searchLabel })).toHaveValue("load");
  expect(exp).not.toBeChecked();
  expect(screen.getByText("study.outputs.gems.noMatchingMetrics")).toBeVisible();
  expect(screen.getByRole("button", { name: "matrix.filter.filterData" })).toBeDisabled();

  await user.click(screen.getByRole("button", { name: "matrix.filter.resetFilters" }));

  expect(exp).toBeChecked();
  expect(screen.queryByText("study.outputs.gems.noMatchingMetrics")).not.toBeInTheDocument();
  expect(editor.getCellContent([1, 0])).toMatchObject({ data: 12 });
  expect(screen.getByRole("button", { name: searchLabel })).toBeVisible();
  expect(screen.getByRole("button", { name: "matrix.filter.filterData" })).toBeEnabled();
});

test("the drawer numbers visible statistics and the grid reads the corresponding source values", async () => {
  vi.mocked(getGemsViewMatrix).mockResolvedValue({
    index: { startDate: "2026-01-01T00:00:00", steps: 1, timeGranularity: "year", stepSize: 1 },
    columns: [
      ["LOAD", "MW", "exp"],
      ["LOAD", "MW", "max"],
      ["COST", "Euro", "exp"],
      ["COST", "Euro", "max"],
    ],
    data: [[2, 8, 20, 45]],
  });
  const { user } = openWorkspace();

  await user.click(await screen.findByRole("checkbox", { name: "exp" }));
  await user.click(screen.getByRole("button", { name: "matrix.filter.filterData" }));

  expect(screen.getByText("matrix.filter.selectedColumns").parentElement).toHaveTextContent("2");

  await user.click(screen.getByRole("button", { name: "matrix.filter.inactive" }));
  await user.type(screen.getAllByPlaceholderText("matrix.filter.enterValue")[0], "2{Enter}");
  await user.click(screen.getByRole("button", { name: "matrix.filter.close" }));
  act(() =>
    editor.onGridSelectionChange?.({
      rows: CompactSelection.fromSingleSelection(0),
      columns: CompactSelection.empty(),
    }),
  );

  expect(editor.columns).toHaveLength(2);
  expect(editor.getCellContent([1, 0])).toMatchObject({ data: 45 });
  expect(screen.getByText("Total").nextElementSibling).toHaveTextContent("45");
});

test("keeps the active hour filter when another area has different metrics", async () => {
  const index = {
    startDate: "2026-01-01T00:00:00",
    steps: 3,
    timeGranularity: "hour",
    stepSize: 1,
  } as const;
  vi.mocked(getGemsViewMatrix)
    .mockResolvedValueOnce({ index, columns: [["LOAD", "MWh", ""]], data: [[1], [2], [3]] })
    .mockResolvedValueOnce({ index, columns: [["COST", "Euro", ""]], data: [[4], [5], [6]] });
  const { user } = openWorkspace(`${outputPath}?aggregation=${hourly.id}`);

  await user.click(await screen.findByRole("button", { name: "matrix.filter.filterData" }));
  await user.click(screen.getByRole("button", { name: "matrix.filter.inactive" }));
  await user.type(screen.getAllByPlaceholderText("matrix.filter.enterValue")[1], "2{Enter}");
  await user.click(screen.getByRole("button", { name: "matrix.filter.close" }));
  await user.click(screen.getByRole("button", { name: "area2_node" }));

  const filter = await screen.findByRole("button", { name: "matrix.filter.filterData" });

  await waitFor(() => expect(filter).toHaveAccessibleDescription("matrix.filter.active"));

  await user.click(filter);

  expect(screen.getByText("matrix.filter.selectedRows").parentElement).toHaveTextContent("1");
});

test("restores column filters after Files but isolates a location with reordered metrics", async () => {
  const matrix: GemsViewMatrix = {
    index: { startDate: "2026-01-01T00:00:00", steps: 1, timeGranularity: "year", stepSize: 1 },
    columns: [
      ["LOAD", "MWh", "exp"],
      ["COST", "Euro", "exp"],
    ],
    data: [[12, 8]],
  };
  vi.mocked(getGemsViewMatrix)
    .mockResolvedValueOnce(matrix)
    .mockResolvedValue({
      ...matrix,
      columns: [...matrix.columns].reverse(),
      data: [[8, 12]],
    });
  const { user } = openWorkspace();
  const filterName = "matrix.filter.filterData";
  const filter = await screen.findByRole("button", { name: filterName });

  await waitFor(() => expect(filter).toBeEnabled());

  expect(getGemsViewMatrix).toHaveBeenCalledWith(
    expect.objectContaining({ timeGranularity: "year", mcYear: undefined }),
    expect.any(AbortSignal),
  );

  await user.click(filter);
  await user.click(screen.getByRole("button", { name: "matrix.filter.inactive" }));
  await user.type(screen.getAllByPlaceholderText("matrix.filter.enterValue")[0], "2{Enter}");
  await user.click(screen.getByRole("button", { name: "matrix.filter.close" }));
  await user.click(screen.getByRole("link", { name: "global.files" }));
  await user.click(await screen.findByRole("link", { name: "global.matrix" }));

  const restoredFilter = await screen.findByRole("button", { name: filterName });

  await waitFor(() => expect(restoredFilter).toHaveAccessibleDescription("matrix.filter.active"));

  // The date column stays visible alongside the selected COST column.
  expect(editor.columns).toHaveLength(2);
  expect(editor.getCellContent([1, 0])).toMatchObject({ data: 8 });

  await user.click(screen.getByRole("button", { name: "area2_node" }));

  await waitFor(() => expect(editor.columns).toHaveLength(3));
  expect(editor.getCellContent([1, 0])).toMatchObject({ data: 8 });
  expect(editor.getCellContent([2, 0])).toMatchObject({ data: 12 });
  expect(screen.getByRole("button", { name: filterName })).not.toHaveAccessibleDescription(
    "matrix.filter.active",
  );
});

test("repairs an unavailable year and distinguishes a missing file from an empty matrix", async () => {
  const request = deferred<GemsViewMatrix>();
  vi.mocked(getGemsViewMatrix)
    .mockRejectedValueOnce(requestError(404, "Missing view file"))
    .mockReturnValueOnce(request.promise);
  const { user, router } = openWorkspace(`${outputPath}?aggregation=${hourly.id}&mcYear=3`);

  expect(await screen.findByText("Missing view file")).toBeVisible();
  expect(router.state.location.search.mcYear).toBe(1);
  expect(getGemsViewMatrix).toHaveBeenCalledWith(
    expect.objectContaining({ mcYear: 1, timeGranularity: "hour" }),
    expect.any(AbortSignal),
  );

  const year = screen.getByRole("spinbutton", { name: "study.outputs.gems.mcYear" });

  await user.clear(year);
  await user.type(year, "3");
  await user.tab();

  expect(year).toHaveValue(1);

  await user.click(screen.getByRole("button", { name: "global.retry" }));

  expect(await screen.findByRole("progressbar")).toBeVisible();

  await act(() => request.resolve(emptyMatrix));

  expect(await screen.findByText("global.noData")).toBeVisible();
  expect(materializeGemsViews).not.toHaveBeenCalled();
});

test.each([
  {
    view: { metricsLocation: [], aggregationPatterns: [] },
    message: "study.outputs.gems.noAggregations",
  },
  {
    view: { ...area, metricsLocation: [] },
    message: "study.outputs.gems.noLocations",
  },
  {
    view: { ...area, aggregationPatterns: [hourly] },
    message: "global.noData",
  },
])("shows $message without querying an incomplete selection", async ({ view, message }) => {
  vi.mocked(getGemsViews).mockResolvedValue({
    status: "READY",
    views: [{ taxonomy: "balance", viewIds: { view_area: view } }],
  });

  openWorkspace(outputPath, 0);

  expect(await screen.findByText(message)).toBeVisible();
  expect(getGemsViewMatrix).not.toHaveBeenCalled();
});

test("returning from Files keeps Prepare pending and picks up results completed while away", async () => {
  const post = deferred<string>();
  vi.mocked(getGemsViews).mockResolvedValue({ status: "NOT_FOUND" });
  vi.mocked(materializeGemsViews).mockReturnValueOnce(post.promise);
  vi.mocked(getTask).mockResolvedValue(completedTask);
  const { user } = openWorkspace();

  await user.click(await screen.findByRole("button", { name: "study.outputs.gems.prepare" }));
  await user.click(screen.getByRole("link", { name: "global.files" }));
  await user.click(await screen.findByRole("link", { name: "global.matrix" }));

  expect(await screen.findByText("study.outputs.gems.preparing")).toBeVisible();

  await user.click(screen.getByRole("link", { name: "global.files" }));
  await findFilesView();
  vi.mocked(getGemsViews).mockResolvedValue(ready);
  await act(() => post.resolve(completedTask.id));
  await user.click(screen.getByRole("link", { name: "global.matrix" }));

  expect(await screen.findByRole("navigation")).toBeVisible();
  expect(materializeGemsViews).toHaveBeenCalledTimes(1);
});

test("a late Prepare response keeps Retry available after the task has failed", async () => {
  const post = deferred<string>();
  vi.mocked(materializeGemsViews).mockReturnValueOnce(post.promise);
  vi.mocked(getGemsViews)
    .mockResolvedValueOnce({ status: "NOT_FOUND" })
    .mockResolvedValueOnce(inProgress)
    .mockResolvedValue({ status: "NOT_FOUND" });
  vi.mocked(getTask).mockResolvedValue({ ...completedTask, status: TaskStatus.Failed });
  const { client, user } = openWorkspace();

  await user.click(await screen.findByRole("button", { name: "study.outputs.gems.prepare" }));

  // A focus refresh discovers the task and its failure before the POST returns its ID.
  await act(() => client.invalidateQueries(metadata));
  await waitFor(() => expect(client.getQueryData(metadata.queryKey)?.status).toBe("NOT_FOUND"));
  await act(() => post.resolve(completedTask.id));

  expect(await screen.findByRole("button", { name: "global.retry" })).toBeVisible();
  expect(screen.getByText("study.outputs.gems.preparationFailed")).toBeVisible();
});

test("a cached completion refreshes late in-progress metadata while the task read is pending", async () => {
  const firstRead = deferred<GemsViewsState>();
  const taskRead = deferred<Task>();
  vi.mocked(getGemsViews).mockReturnValueOnce(firstRead.promise);
  vi.mocked(getTask).mockReturnValue(taskRead.promise);
  const { client } = openWorkspace();
  client.setQueryData(taskQueries.detail(completedTask.id).queryKey, completedTask);

  await act(() => firstRead.resolve(inProgress));

  expect(await screen.findByRole("navigation")).toBeVisible();
});

test.each([
  {
    status: TaskStatus.Failed,
    result: { success: false, message: "Missing metric_location column" },
    message: "Missing metric_location column",
    retryTaskId: "retry-task",
  },
  // A concurrent preparation already finished when Retry was clicked (HTTP 417).
  {
    status: TaskStatus.Cancelled,
    result: undefined,
    message: "study.outputs.gems.preparationCancelled",
    retryTaskId: undefined,
  },
] as const)(
  "restores $message after Files when metadata becomes NOT_FOUND before the final poll",
  async ({ status, result, message, retryTaskId }) => {
    const finalPoll = deferred<Task>();
    const task = taskSchema.parse({ ...completedTask, status, result });
    vi.mocked(getGemsViews)
      .mockResolvedValueOnce(inProgress)
      .mockResolvedValue({ status: "NOT_FOUND" });
    vi.mocked(getTask).mockImplementation(({ id }) =>
      id === task.id ? finalPoll.promise : Promise.resolve({ ...completedTask, id }),
    );
    vi.mocked(materializeGemsViews).mockResolvedValue(retryTaskId);
    const { client, user } = openWorkspace();

    await screen.findByText("study.outputs.gems.preparing");
    await act(() => client.invalidateQueries(metadata));
    await user.click(screen.getByRole("link", { name: "global.files" }));
    await findFilesView();

    await act(() => finalPoll.resolve(task));
    await user.click(screen.getByRole("link", { name: "global.matrix" }));

    expect(await screen.findByText(message)).toBeVisible();
    expect(materializeGemsViews).not.toHaveBeenCalled();

    vi.mocked(getGemsViews).mockResolvedValue({ status: "READY", views: [] });
    await user.click(screen.getByRole("button", { name: "global.retry" }));

    expect(await screen.findByText("study.outputs.gems.noViews")).toBeVisible();
    expect(materializeGemsViews).toHaveBeenCalledWith(outputParams);
  },
);

test("retries a transient task error and offers preparation again when the task has expired", async () => {
  vi.mocked(getTask)
    .mockRejectedValueOnce(new Error("Task service unavailable"))
    .mockRejectedValue(requestError(404, "Task not found"));
  vi.mocked(getGemsViews)
    .mockResolvedValueOnce({ status: "IN_PROGRESS", taskId: "expired-task" })
    .mockResolvedValue({ status: "NOT_FOUND" });
  const { client, user } = openWorkspace();

  await screen.findByText("Task service unavailable");
  await act(() => client.invalidateQueries(metadata));

  expect(screen.getByText("Task service unavailable")).toBeVisible();

  await user.click(screen.getByRole("button", { name: "global.retry" }));

  expect(await screen.findByRole("button", { name: "study.outputs.gems.prepare" })).toBeVisible();
  expect(materializeGemsViews).not.toHaveBeenCalled();
});

test("an ordinary metadata error retries the read without starting preparation", async () => {
  vi.mocked(getGemsViews).mockRejectedValueOnce(requestError(404, "Output not found"));
  const { user } = openWorkspace();

  expect(await screen.findByText("Output not found")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "global.retry" }));

  expect(await screen.findByRole("navigation")).toBeVisible();
  expect(materializeGemsViews).not.toHaveBeenCalled();
});

test("keeps the preparation error and retries on demand after visiting Files", async () => {
  vi.mocked(getGemsViews).mockResolvedValue({ status: "NOT_FOUND" });
  vi.mocked(materializeGemsViews)
    .mockRejectedValueOnce(requestError(404, "This output contains no GEMS views"))
    .mockResolvedValueOnce(undefined);
  const { user } = openWorkspace();

  await user.click(await screen.findByRole("button", { name: "study.outputs.gems.prepare" }));
  await screen.findByRole("button", { name: "global.retry" });
  await user.click(screen.getByRole("link", { name: "global.files" }));
  await user.click(await screen.findByRole("link", { name: "global.matrix" }));

  expect(await screen.findByText("This output contains no GEMS views")).toBeVisible();

  vi.mocked(getGemsViews).mockResolvedValue(ready);
  await user.click(screen.getByRole("button", { name: "global.retry" }));

  expect(await screen.findByRole("navigation")).toBeVisible();
});

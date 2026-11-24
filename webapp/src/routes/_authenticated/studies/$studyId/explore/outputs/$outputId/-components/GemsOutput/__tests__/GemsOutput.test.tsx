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
import { getGemsViews, materializeGemsViews } from "@/services/api/studies/outputs/gemsViews";
import type { GemsViewsState } from "@/services/api/studies/outputs/gemsViews/types";
import { getTask } from "@/services/api/tasks";
import { TaskStatus } from "@/services/api/tasks/constants";
import { taskSchema } from "@/services/api/tasks/schemas";
import type { Task } from "@/services/api/tasks/types";
import { createQueryClient, createQueryWrapper, deferred } from "@/tests/queryUtils";
import { RouterProvider } from "@tanstack/react-router";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError } from "axios";
import { createOutputTestRouter } from "../../../../-shared/__tests__/createOutputTestRouter";
import GemsOutput from "..";

vi.mock("@/services/api/studies/outputs/gemsViews");
vi.mock("@/services/api/tasks");

const output = { studyId: "study", outputId: "output" };
const metadata = outputQueries.gemsViews(output);
const annual = { id: "annual_all_scenario", scenario: true, timeGranularity: "year" } as const;
const hourly = { id: "hourly_per_scenario", scenario: false, timeGranularity: "hour" } as const;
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

function openWorkspace(href = "/studies/study/explore/outputs/output") {
  const client = createQueryClient();
  const user = userEvent.setup();

  const router = createOutputTestRouter(href, () => <GemsOutput {...output} outputName="Winter" />);
  const { unmount } = render(<RouterProvider router={router} />, {
    wrapper: createQueryWrapper(client),
  });

  async function chooseOption(field: HTMLElement, name: string) {
    await user.click(field);
    await user.click(screen.getByRole("option", { name }));
  }

  return { client, user, chooseOption, router, unmount };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(getGemsViews).mockResolvedValue(ready);
});

test("preserves the selection and search even if metadata refresh fails while browsing files", async () => {
  const { client, user, chooseOption, router } = openWorkspace();

  await user.type(await screen.findByRole("searchbox"), "area2");
  await user.click(screen.getByRole("button", { name: "area2_node" }));
  await chooseOption(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
    hourly.id,
  );

  await user.click(screen.getByRole("button", { name: "study.outputs.gems.openFiles" }));
  expect(screen.queryByRole("navigation")).not.toBeInTheDocument();

  vi.mocked(getGemsViews).mockRejectedValueOnce(new Error("Refresh failed"));
  await act(() => client.invalidateQueries(metadata));
  act(() => router.history.back());

  expect(await screen.findByRole("alert")).toHaveTextContent("Refresh failed");
  expect(screen.getByRole("searchbox")).toHaveValue("area2");
  expect(screen.getByRole("button", { name: "area2_node" })).toHaveAttribute("aria-current");
  expect(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
  ).toHaveTextContent(hourly.id);

  act(() => router.history.forward());
  expect(
    await screen.findByRole("button", { name: "study.outputs.gems.backToResults" }),
  ).toBeVisible();
});

test("opens a copied Files URL with its result selection intact", async () => {
  const { user, chooseOption, router, unmount } = openWorkspace();
  await user.click(await screen.findByRole("button", { name: "area2_node" }));
  await chooseOption(
    screen.getByRole("combobox", { name: "study.outputs.gems.aggregation" }),
    hourly.id,
  );
  await user.click(screen.getByRole("button", { name: "study.outputs.gems.openFiles" }));
  await screen.findByRole("button", { name: "study.outputs.gems.backToResults" });

  const copiedUrl = router.history.location.href;
  expect(router.state.location.search).toEqual({
    category: "balance",
    view: "view_area",
    location: "area2_node",
    aggregation: hourly.id,
    mode: "files",
  });
  unmount();

  const reopened = openWorkspace(copiedUrl);
  await reopened.user.click(
    await screen.findByRole("button", { name: "study.outputs.gems.backToResults" }),
  );
  expect(await screen.findByRole("button", { name: "area2_node" })).toHaveAttribute("aria-current");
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

test("explains the missing aggregation when a view also has no locations", async () => {
  vi.mocked(getGemsViews).mockResolvedValue({
    status: "READY",
    views: [
      {
        taxonomy: "balance",
        viewIds: { view_area: { metricsLocation: [], aggregationPatterns: [] } },
      },
    ],
  });

  openWorkspace();

  expect(await screen.findByText("study.outputs.gems.noAggregations")).toBeVisible();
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
  "shows $message even if NOT_FOUND arrives first and waits for retry",
  async ({ status, result, message, retryTaskId }) => {
    const finalPoll = deferred<Task>();
    const task = taskSchema.parse({
      id: "task",
      name: "Prepare views",
      creationDateUtc: "2026-01-01",
      status,
      result,
    });
    vi.mocked(getGemsViews)
      .mockResolvedValueOnce({ status: "IN_PROGRESS", taskId: task.id })
      .mockResolvedValue({ status: "NOT_FOUND" });
    vi.mocked(getTask)
      .mockReturnValueOnce(finalPoll.promise)
      .mockResolvedValue({ ...task, id: "retry-task", status: TaskStatus.Completed });
    vi.mocked(materializeGemsViews).mockResolvedValue(retryTaskId);
    const { client, user } = openWorkspace();

    await screen.findByText("study.outputs.gems.preparing");
    await act(() => client.invalidateQueries(metadata));
    await act(() => finalPoll.resolve(task));

    expect(await screen.findByText(message)).toBeVisible();
    expect(materializeGemsViews).not.toHaveBeenCalled();

    vi.mocked(getGemsViews).mockResolvedValue({ status: "READY", views: [] });
    await user.click(screen.getByRole("button", { name: "global.retry" }));

    expect(await screen.findByText("study.outputs.gems.noViews")).toBeVisible();
    expect(materializeGemsViews).toHaveBeenCalledWith(output);
  },
);

test("retries a transient task error and offers preparation again when the task has expired", async () => {
  const missingTask = Object.assign(new AxiosError("Task not found"), {
    response: { status: 404 },
  });
  vi.mocked(getTask)
    .mockRejectedValueOnce(new Error("Task service unavailable"))
    .mockRejectedValue(missingTask);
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
  vi.mocked(getGemsViews).mockRejectedValueOnce(new Error("HTTP 404"));
  const { user } = openWorkspace();

  expect(await screen.findByText("HTTP 404")).toBeVisible();
  await user.click(screen.getByRole("button", { name: "global.retry" }));

  expect(await screen.findByRole("navigation")).toBeVisible();
  expect(materializeGemsViews).not.toHaveBeenCalled();
});

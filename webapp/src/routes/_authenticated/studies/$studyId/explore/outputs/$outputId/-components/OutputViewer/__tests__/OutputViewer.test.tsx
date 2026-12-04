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

import studySyntheses from "@/redux/ducks/studySyntheses";
import { getOutputs } from "@/services/api/studies/outputs";
import type { Output } from "@/services/api/studies/outputs/types";
import { getStudySynthesis } from "@/services/api/study";
import { mockHTMLCanvasElement } from "@/tests/mocks/mockHTMLCanvasElement";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { configureStore } from "@reduxjs/toolkit";
import { RouterProvider } from "@tanstack/react-router";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import { Route as outputRoute } from "../../..";
import { createOutputTestRouter } from "../../../../-shared/__tests__/createOutputTestRouter";
import { output } from "../../../../-shared/__tests__/fixtures";

vi.mock("@/services/api/studies/outputs", () => ({ getOutputs: vi.fn() }));
vi.mock("@/services/api/studies/outputs/gemsViews", () => ({
  getGemsViews: vi.fn().mockResolvedValue({ status: "READY", views: [] }),
}));
vi.mock("@/services/api/study", () => ({
  getStudySynthesis: vi.fn().mockResolvedValue({
    study_id: "study",
    areas: {
      north: { name: "North", links: { south: {} } },
      south: { name: "South", links: { west: {} } },
      west: { name: "West", links: {} },
    },
    districts: {},
  }),
}));
vi.mock("../../OutputMatrixViewer", () => ({
  default: ({ item }: { item: { id: string } }) => <p>Matrix for {item.id}</p>,
}));

function openOutput(overrides: Partial<Output> = {}) {
  vi.mocked(getOutputs).mockResolvedValue([
    { ...output, ...overrides },
    { ...output, id: "next" },
  ]);
  const store = configureStore({ reducer: { studySyntheses } });
  const router = createOutputTestRouter("/studies/study/explore/outputs/run");

  render(
    <Provider store={store}>
      <RouterProvider router={router} />
    </Provider>,
    { wrapper: createQueryWrapper(createQueryClient()) },
  );

  return router;
}

beforeAll(async () => {
  mockHTMLCanvasElement();
  await outputRoute.options.component?.preload?.();
});

test("opens GEMS results from a direct link and resets Files when the study or run changes", async () => {
  const router = openOutput();
  const user = userEvent.setup();
  const files = { name: "study.outputs.gems.openFiles" };

  for (const params of [
    { studyId: "another-study", outputId: "run" },
    { studyId: "another-study", outputId: "next" },
  ]) {
    await user.click(await screen.findByRole("button", files));
    await act(() => router.navigate({ to: "/studies/$studyId/explore/outputs/$outputId", params }));
    expect(await screen.findByRole("button", files)).toBeVisible();
  }

  const backToOutputs = screen.getByRole("link", { name: "study.outputs.backToOutputs" });

  expect(backToOutputs).not.toHaveAttribute("aria-current");

  await user.click(backToOutputs);

  expect(await screen.findByText("Output list")).toBeVisible();
});

test("keeps the legacy area search when switching to link results", async () => {
  openOutput({ outputType: "LEGACY", synthesis: false });
  const user = userEvent.setup();

  expect(await screen.findByText("Matrix for north")).toBeVisible();
  expect(screen.queryByRole("button", { name: "study.outputs.gems.openFiles" })).toBeNull();

  await user.type(screen.getByPlaceholderText("global.search"), "North{Enter}");
  await user.click(screen.getByDisplayValue("study.areas"));

  expect(screen.queryByRole("option", { name: "study.synthesis" })).toBeNull();

  await user.click(screen.getByRole("option", { name: "study.links" }));

  expect(screen.getByText("North / South")).toBeVisible();
  expect(screen.queryByText("South / West")).toBeNull();
  expect(screen.getByText("Matrix for north%south")).toBeVisible();
});

test("shows the synthesis error when a legacy output cannot load its navigation", async () => {
  vi.mocked(getStudySynthesis).mockRejectedValueOnce({
    isAxiosError: true,
    response: { data: { description: "Synthesis unavailable" } },
  });

  openOutput({ outputType: "LEGACY" });

  expect(await screen.findByText("Synthesis unavailable")).toBeVisible();
});

test("an archived direct link returns to the output list", async () => {
  openOutput({ archived: true });

  expect(await screen.findByText("Output list")).toBeVisible();
});

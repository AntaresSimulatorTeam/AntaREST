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
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { configureStore } from "@reduxjs/toolkit";
import { RouterProvider } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import {
  createOutputTestRouter,
  preloadOutputViewer,
} from "../../../../-shared/__tests__/createOutputTestRouter";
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

function openOutput(overrides: Partial<Output> = {}, href = "/studies/study/explore/outputs/run") {
  vi.mocked(getOutputs).mockResolvedValue([{ ...output, ...overrides }]);
  const store = configureStore({ reducer: { studySyntheses } });
  const router = createOutputTestRouter(href);

  render(
    <Provider store={store}>
      <RouterProvider router={router} />
    </Provider>,
    { wrapper: createQueryWrapper(createQueryClient()) },
  );

  return router;
}

beforeAll(preloadOutputViewer);

test("returns to the output list from a direct GEMS results link", async () => {
  openOutput();
  const user = userEvent.setup();
  const backToOutputs = await screen.findByRole("link", { name: "study.outputs.backToOutputs" });

  expect(backToOutputs).not.toHaveAttribute("aria-current");

  await user.click(backToOutputs);

  expect(await screen.findByText("Output list")).toBeVisible();
});

test("a legacy Files link returns to the same output's results", async () => {
  const router = openOutput({ outputType: "LEGACY" }, "/studies/study/explore/outputs/run/files");

  expect(await screen.findByText("Matrix for north")).toBeVisible();
  expect(router.state.location.pathname).toBe("/studies/study/explore/outputs/run");
});

test("keeps the legacy area search when switching to link results", async () => {
  openOutput({ outputType: "LEGACY", synthesis: false });
  const user = userEvent.setup();

  expect(await screen.findByText("Matrix for north")).toBeVisible();
  expect(screen.queryByRole("link", { name: "global.files" })).toBeNull();

  await user.type(screen.getByPlaceholderText("study.outputs.searchAreas"), "North{Enter}");
  await user.click(screen.getByDisplayValue("study.areas"));

  expect(screen.queryByRole("option", { name: "study.synthesis" })).toBeNull();

  await user.click(screen.getByRole("option", { name: "study.links" }));

  expect(screen.getByPlaceholderText("study.outputs.searchLinks")).toBeVisible();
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

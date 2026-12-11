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

import "../-shared/__tests__/setup";

import DialogProvider from "@/components/dialogs/DialogProvider";
import { jobQueries } from "@/queries/jobs/queries";
import { outputKeys } from "@/queries/outputs/keys";
import { outputQueries } from "@/queries/outputs/queries";
import { deleteOutput } from "@/services/api/studies/outputs";
import { createQueryClient, createQueryWrapper, deferred } from "@/tests/queryUtils";
import { createTheme, ThemeProvider } from "@mui/material";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route as outputsRoute } from "..";
import { output } from "../-shared/__tests__/fixtures";

vi.mock("@/components/dialogs/DigestDialog", () => ({ default: vi.fn() }));
vi.mock("@/routes/_authenticated/tasks/-components/LaunchJobLogView", () => ({ default: vi.fn() }));
vi.mock("@/services/api/studies/outputs", () => ({ deleteOutput: vi.fn() }));

beforeAll(async () => {
  await outputsRoute.options.component?.preload?.();
});

test("switching studies dismisses an unconfirmed deletion and preserves a confirmed one", async () => {
  const client = createQueryClient();
  const user = userEvent.setup();
  const deletion = deferred<void>();
  vi.mocked(deleteOutput).mockReturnValue(deletion.promise);

  for (const studyId of ["a", "b"]) {
    client.setQueryData(jobQueries.list(studyId).queryKey, []);
    client.setQueryData(outputQueries.list(studyId).queryKey, [
      { ...output, name: `Run in ${studyId}` },
    ]);
  }

  const root = createRootRoute({
    component: () => (
      <DialogProvider>
        <Outlet />
      </DialogProvider>
    ),
  });
  const authenticated = createRoute({ getParentRoute: () => root, id: "_authenticated" });
  const list = createRoute({
    getParentRoute: () => authenticated,
    path: "studies/$studyId/explore/outputs/",
    component: outputsRoute.options.component,
  });
  const router = createRouter({
    routeTree: root.addChildren([authenticated.addChildren([list])]),
    defaultPendingMinMs: 0,
    history: createMemoryHistory({ initialEntries: ["/studies/a/explore/outputs"] }),
  });

  render(
    <ThemeProvider theme={createTheme({ cssVariables: true })}>
      <RouterProvider router={router} />
    </ThemeProvider>,
    { wrapper: createQueryWrapper(client) },
  );

  await user.click(within(await screen.findByLabelText("global.delete")).getByRole("button"));
  await screen.findByRole("dialog");

  await act(() =>
    router.navigate({ to: "/studies/$studyId/explore/outputs", params: { studyId: "b" } }),
  );

  expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  expect(deleteOutput).not.toHaveBeenCalled();
  expect(await screen.findByRole("link", { name: "Run in b" })).toBeVisible();

  await user.click(within(screen.getByLabelText("global.delete")).getByRole("button"));
  const dialog = await screen.findByRole("dialog");
  await user.click(within(dialog).getByRole("button", { name: "global.confirm" }));
  await act(() =>
    router.navigate({ to: "/studies/$studyId/explore/outputs", params: { studyId: "a" } }),
  );

  await waitFor(() =>
    expect(deleteOutput).toHaveBeenCalledWith({ studyId: "b", outputId: output.id }),
  );
  expect(client.isMutating({ mutationKey: outputKeys.list("b") })).toBe(1);
  expect(client.getQueryData(outputQueries.list("b").queryKey)).toEqual([]);
  expect(await screen.findByRole("link", { name: "Run in a" })).toBeVisible();

  await act(() => deletion.resolve());
});

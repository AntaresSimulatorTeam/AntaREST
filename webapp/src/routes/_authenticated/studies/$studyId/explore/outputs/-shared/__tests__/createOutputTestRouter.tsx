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

import DialogProvider from "@/components/dialogs/DialogProvider";
import { mockHTMLCanvasElement } from "@/tests/mocks/mockHTMLCanvasElement";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
} from "@tanstack/react-router";
import { Route as filesRoute } from "../../$outputId/files";
import { Route as outputRoute } from "../../$outputId/route";

export async function preloadOutputViewer() {
  mockHTMLCanvasElement();
  await outputRoute.options.component?.preload?.();
}

export function createOutputTestRouter(href: string, component = outputRoute.options.component) {
  // Provided by the app root route
  const root = createRootRoute({
    component: () => (
      <DialogProvider>
        <Outlet />
      </DialogProvider>
    ),
  });
  const authenticated = createRoute({ getParentRoute: () => root, id: "_authenticated" });
  const output = createRoute({
    getParentRoute: () => authenticated,
    path: "studies/$studyId/explore/outputs/$outputId",
    validateSearch: outputRoute.options.validateSearch,
    component,
  });
  const files = createRoute({
    getParentRoute: () => output,
    path: "files/",
    validateSearch: filesRoute.options.validateSearch,
    component: filesRoute.options.component,
  });
  const routeTree = root.addChildren([
    authenticated.addChildren([
      output.addChildren([files]),
      createRoute({
        getParentRoute: () => authenticated,
        path: "studies/$studyId/explore/outputs/",
        component: () => <p>Output list</p>,
      }),
    ]),
  ]);

  return createRouter({
    routeTree,
    defaultPendingMinMs: 0,
    history: createMemoryHistory({ initialEntries: [href] }),
  });
}

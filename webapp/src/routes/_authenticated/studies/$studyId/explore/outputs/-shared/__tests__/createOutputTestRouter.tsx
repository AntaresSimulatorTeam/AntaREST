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

import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
} from "@tanstack/react-router";
import { Route as outputRoute } from "../../$outputId/index";
import { preserveOutputSelectionIds } from "../../$outputId/-search";

export function createOutputTestRouter(href: string, component = outputRoute.options.component) {
  const root = createRootRoute();
  const authenticated = createRoute({ getParentRoute: () => root, id: "_authenticated" });
  const routeTree = root.addChildren([
    authenticated.addChildren([
      createRoute({
        getParentRoute: () => authenticated,
        path: "studies/$studyId/explore/outputs/$outputId/",
        validateSearch: outputRoute.options.validateSearch,
        component,
      }),
      createRoute({
        getParentRoute: () => authenticated,
        path: "studies/$studyId/explore/outputs/",
        component: () => <p>Output list</p>,
      }),
    ]),
  ]);

  return createRouter({
    routeTree,
    rewrite: { input: preserveOutputSelectionIds },
    defaultPendingMinMs: 0,
    history: createMemoryHistory({ initialEntries: [href] }),
  });
}

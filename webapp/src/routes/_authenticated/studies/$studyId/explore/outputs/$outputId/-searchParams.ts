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

import { getRouteApi } from "@tanstack/react-router";
import z from "zod";

export const outputRoute = getRouteApi(
  "/_authenticated/studies/$studyId/explore/outputs/$outputId",
);

const selectionId = z.string().min(1).optional().catch(undefined);

export const searchSchema = z.object({
  category: selectionId,
  view: selectionId,
  location: selectionId,
  aggregation: selectionId,
  mcYear: z.int().positive().optional().catch(undefined),
  // File path within the output, used for the file explorer
  path: z.string().min(1).optional().catch(undefined),
});

export type GemsOutputSearch = z.infer<typeof searchSchema>;

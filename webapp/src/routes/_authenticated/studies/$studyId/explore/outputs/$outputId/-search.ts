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
  "/_authenticated/studies/$studyId/explore/outputs/$outputId/",
);

const selectionId = z.string().min(1).optional().catch(undefined);

const searchSchema = z.object({
  category: selectionId,
  view: selectionId,
  location: selectionId,
  aggregation: selectionId,
  mode: z.literal("files").optional().catch(undefined),
});

export type GemsOutputSearch = z.infer<typeof searchSchema>;

export function validateOutputSearch(search: Record<string, unknown>): GemsOutputSearch {
  return searchSchema.parse(search);
}

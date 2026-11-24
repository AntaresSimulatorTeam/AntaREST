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

import { defaultParseSearch, getRouteApi } from "@tanstack/react-router";
import z from "zod";

export const outputRoute = getRouteApi(
  "/_authenticated/studies/$studyId/explore/outputs/$outputId/",
);

const selectionId = z.string().min(1).optional().catch(undefined);

const selectionSchema = z.object({
  category: selectionId,
  view: selectionId,
  location: selectionId,
  aggregation: selectionId,
});

const searchSchema = selectionSchema.extend({
  mode: z.literal("files").optional().catch(undefined),
});

export type GemsOutputSearch = z.infer<typeof searchSchema>;

export function preserveOutputSelectionIds({ url }: { url: URL }) {
  if (!url.search || !/^\/studies\/[^/]+\/explore\/outputs\/[^/]+\/?$/i.test(url.pathname)) {
    return url;
  }

  // TanStack reads unquoted values like 1.0 or true as JSON before route validation.
  // Quote literal IDs from external links; links copied from the app already parse as strings.
  const parsed: Record<string, unknown> = defaultParseSearch(url.search);

  for (const key of Object.keys(selectionSchema.shape)) {
    const values = url.searchParams.getAll(key);

    if (values.length === 1 && typeof parsed[key] !== "string") {
      url.searchParams.set(key, JSON.stringify(values[0]));
    }
  }

  return url;
}

export function validateOutputSearch(search: Record<string, unknown>): GemsOutputSearch {
  return searchSchema.parse(search);
}

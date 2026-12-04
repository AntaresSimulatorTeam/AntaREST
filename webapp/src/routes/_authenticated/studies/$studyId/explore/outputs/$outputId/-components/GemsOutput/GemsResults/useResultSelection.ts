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

import type { GemsViews } from "@/services/api/studies/outputs/gemsViews/types";
import { useEffect } from "react";
import { outputRoute, type GemsOutputSearch } from "../../../-search";

type View = GemsViews[number]["viewIds"][string];
type ResultSelection = Pick<GemsOutputSearch, "category" | "view" | "location" | "aggregation">;

function hasResultsMetadata(view: View) {
  return view.metricsLocation.length > 0 && view.aggregationPatterns.length > 0;
}

function resolveId(id: string | undefined, options: string[], fallback = options.at(0)) {
  return id !== undefined && options.includes(id) ? id : fallback;
}

function resolveResultSelection(views: GemsViews, requested: ResultSelection) {
  const categories = views.map(({ taxonomy }) => taxonomy);
  const category = resolveId(
    requested.category,
    categories,
    views.find(({ viewIds }) => Object.values(viewIds).some(hasResultsMetadata))?.taxonomy,
  );
  const viewMetadata = views.find(({ taxonomy }) => taxonomy === category)?.viewIds ?? {};
  const viewIds = Object.keys(viewMetadata);
  const view = resolveId(
    requested.view,
    viewIds,
    viewIds.find((id) => hasResultsMetadata(viewMetadata[id])),
  );
  const metadata = view === undefined ? undefined : viewMetadata[view];
  const locations = metadata?.metricsLocation.map(({ id }) => id) ?? [];
  const aggregations = metadata?.aggregationPatterns.map(({ id }) => id) ?? [];

  return {
    selection: {
      category,
      view,
      location: resolveId(requested.location, locations),
      aggregation: resolveId(requested.aggregation, aggregations),
    },
    options: { categories, viewIds, locations, aggregations },
  };
}

function useResultSelection(views: GemsViews) {
  const search = outputRoute.useSearch();
  const navigate = outputRoute.useNavigate();
  const { selection, options } = resolveResultSelection(views, search);
  const { category, view, location, aggregation } = selection;

  // Fill in a direct link or repair stale IDs without adding a Back-button step.
  useEffect(() => {
    if (
      search.category !== category ||
      search.view !== view ||
      search.location !== location ||
      search.aggregation !== aggregation
    ) {
      void navigate({
        search: (prev) => ({ ...prev, category, view, location, aggregation }),
        replace: true,
        resetScroll: false,
      });
    }
  }, [search, category, view, location, aggregation, navigate]);

  const select = (change: Partial<ResultSelection>) => {
    void navigate({
      search: (prev) => ({
        ...prev,
        ...resolveResultSelection(views, { ...prev, ...change }).selection,
      }),
      resetScroll: false,
    });
  };

  return { selection, options, select };
}

export default useResultSelection;

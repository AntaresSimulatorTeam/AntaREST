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

import type {
  GemsViewMatrixParams,
  GemsViews,
} from "@/services/api/studies/outputs/gemsViews/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import { useEffect } from "react";
import { outputRoute, type GemsOutputSearch } from "../../../-searchParams";

type View = GemsViews[number]["viewIds"][string];
type ResultSelection =
  | { status: "no-views" }
  | { status: "no-category-views" }
  | { status: "no-aggregations" }
  | { status: "no-locations" }
  | { status: "no-years" }
  | { status: "ready"; params: Omit<GemsViewMatrixParams, keyof OutputParams> };

function resolveMatrixRequest(
  { category, view, location, mcYear }: GemsOutputSearch,
  pattern: View["aggregationPatterns"][number] | undefined,
): ResultSelection {
  if (category === undefined) {
    return { status: "no-views" };
  }

  if (view === undefined) {
    return { status: "no-category-views" };
  }

  // A view without patterns also has no locations. Explain the missing pattern first.
  if (!pattern) {
    return { status: "no-aggregations" };
  }

  if (location === undefined) {
    return { status: "no-locations" };
  }

  if (!pattern.scenario && mcYear === undefined) {
    return { status: "no-years" };
  }

  return {
    status: "ready",
    params: {
      viewId: view,
      metricLocation: location,
      timeGranularity: pattern.timeGranularity,
      mcYear,
    },
  };
}

function hasResultsMetadata({ metricsLocation, aggregationPatterns }: View) {
  return metricsLocation.length > 0 && aggregationPatterns.length > 0;
}

function resolveId(id: string | undefined, options: string[], fallback = options.at(0)) {
  return id !== undefined && options.includes(id) ? id : fallback;
}

function resolveResultSelection(views: GemsViews, nbYears: number, requested: GemsOutputSearch) {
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

  const aggregation = resolveId(requested.aggregation, aggregations);
  const pattern = metadata?.aggregationPatterns.find(({ id }) => id === aggregation);
  const year = requested.mcYear !== undefined && requested.mcYear <= nbYears ? requested.mcYear : 1;
  const mcYear = pattern?.scenario === false && nbYears > 0 ? year : undefined;

  return {
    pattern,
    selection: {
      category,
      view,
      location: resolveId(requested.location, locations),
      aggregation,
      mcYear,
    },
    options: { categories, viewIds, locations, aggregations },
  };
}

function useResultSelection(views: GemsViews, nbYears: number) {
  const search = outputRoute.useSearch();
  const navigate = outputRoute.useNavigate();
  const { selection, options, pattern } = resolveResultSelection(views, nbYears, search);
  const { category, view, location, aggregation, mcYear } = selection;

  // Fill in a direct link or repair stale IDs without adding a Back-button step.
  useEffect(() => {
    if (
      search.category !== category ||
      search.view !== view ||
      search.location !== location ||
      search.aggregation !== aggregation ||
      search.mcYear !== mcYear
    ) {
      void navigate({
        search: (prev) => ({ ...prev, category, view, location, aggregation, mcYear }),
        replace: true,
        resetScroll: false,
      });
    }
  }, [search, category, view, location, aggregation, mcYear, navigate]);

  function select(change: GemsOutputSearch) {
    void navigate({
      search: (prev) => ({
        ...prev,
        ...resolveResultSelection(views, nbYears, { ...prev, ...change }).selection,
      }),
      resetScroll: false,
    });
  }

  return { selection, options, result: resolveMatrixRequest(selection, pattern), select };
}

export default useResultSelection;

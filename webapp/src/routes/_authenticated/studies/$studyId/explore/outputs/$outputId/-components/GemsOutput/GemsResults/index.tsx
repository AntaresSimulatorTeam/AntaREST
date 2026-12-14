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

import SelectFE from "@/components/fieldEditors/SelectFE";
import type { MatrixFilterHandle } from "@/components/Matrix/components/MatrixFilter/types";
import EmptyView from "@/components/page/EmptyView";
import { outputQueries } from "@/queries/outputs/queries";
import type { GemsViews } from "@/services/api/studies/outputs/gemsViews/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import FilterListIcon from "@mui/icons-material/FilterList";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Badge, Box, IconButton, Tooltip } from "@mui/material";
import { useQueries } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import OutputCategorySelect from "../../OutputCategorySelect";
import OutputColumnSearch from "../../OutputColumnSearch";
import OutputResultsLayout from "../../OutputResultsLayout";
import OutputStatisticsFilter from "../../OutputStatisticsFilter";
import OutputToolbar from "../../OutputToolbar";
import { outputSelectSlots } from "../../styles";
import GemsResultMatrix from "./GemsResultMatrix";
import { filterColumns } from "./GemsResultMatrix/adapter";
import MonteCarloYearField from "./MonteCarloYearField";
import useResultSelection from "./useResultSelection";

interface Props extends OutputParams {
  nbYears: number;
  views: GemsViews;
}

function GemsResults({ studyId, outputId, views, nbYears }: Props) {
  const { t } = useTranslation();
  const { selection, options, pattern, select } = useResultSelection(views, nbYears);
  const { category, view, location, aggregation, mcYear } = selection;
  const [filter, setFilter] = useState<MatrixFilterHandle | null>(null);
  const [searches, setSearches] = useState<string[]>([]);
  const [inputSearch, setInputSearch] = useState("");
  const [stats, setStats] = useState<string[]>();
  const [pendingFilter, setPendingFilter] = useState<string>();

  const params =
    view !== undefined &&
    location !== undefined &&
    pattern &&
    (pattern.scenario || mcYear !== undefined)
      ? {
          studyId,
          outputId,
          viewId: view,
          metricLocation: location,
          timeGranularity: pattern.timeGranularity,
          mcYear,
        }
      : undefined;
  const queries = params ? [outputQueries.gemsViewMatrix(params)] : [];
  const matrix = useQueries({ queries }).at(0);
  const result = matrix?.data;

  const statistics = useMemo(
    () => [...new Set(result?.columns.map(([, , stat]) => stat).filter(Boolean))],
    [result?.columns],
  );
  const selectedStats = useMemo(() => {
    // An empty selection is intentional. A selection from a different view may not apply.
    if (!stats?.length) {
      return stats;
    }

    const available = statistics.filter((stat) => stats.includes(stat));

    return available.length ? available : undefined;
  }, [statistics, stats]);
  const data = useMemo(() => {
    const terms = inputSearch ? [...searches, inputSearch] : searches;

    return result && filterColumns(result, terms, selectedStats);
  }, [result, searches, inputSearch, selectedStats]);

  const canFilter = matrix?.isPending || !!data?.columns.length;
  const selectionKey = JSON.stringify(selection);

  // A click during a year change belongs only to the matrix being loaded.
  useEffect(() => {
    if (!pendingFilter) {
      return;
    }

    if (!canFilter || pendingFilter !== selectionKey) {
      setPendingFilter(undefined);
    } else if (filter) {
      setPendingFilter(undefined);
      filter.toggleFilter();
    }
  }, [pendingFilter, selectionKey, canFilter, filter]);

  if (views.length === 0) {
    return <EmptyView title={t("study.outputs.gems.noViews")} icon={GridOffIcon} />;
  }

  function renderResult() {
    if (category === undefined || view === undefined) {
      return <EmptyView title={t("study.outputs.gems.noCategoryViews")} />;
    }

    // Locations are read from files for each aggregation pattern, so a view without patterns has neither.
    if (!pattern) {
      return <EmptyView title={t("study.outputs.gems.noAggregations")} />;
    }

    if (location === undefined) {
      return <EmptyView title={t("study.outputs.gems.noLocations")} />;
    }

    if (!matrix || !params) {
      return <EmptyView title={t("global.noData")} />;
    }

    return (
      <GemsResultMatrix
        ref={setFilter}
        params={params}
        query={matrix}
        data={data}
        onResetFilters={handleResetFilters}
      />
    );
  }

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleResetFilters() {
    setSearches([]);
    setInputSearch("");
    setStats(undefined);
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <OutputResultsLayout
      splitId="gems-results"
      category={
        category !== undefined && (
          <OutputCategorySelect
            options={options.categories}
            value={category}
            onChange={(category) => select({ category })}
          />
        )
      }
      navigationLabel={t("study.outputs.gems.locations")}
      searchPlaceholder={t("study.outputs.gems.searchLocations")}
      listKey={JSON.stringify([category, view])}
      list={options.locations.map((id) => ({ id, label: id }))}
      value={location}
      onSelect={(location) => select({ location })}
    >
      <OutputToolbar
        selectors={
          <>
            <SelectFE
              label={t("study.outputs.gems.view")}
              options={options.viewIds}
              value={view ?? ""}
              disabled={view === undefined}
              onChange={({ target }) => select({ view: target.value })}
              size="extra-small"
              slotProps={outputSelectSlots}
              sx={{ minWidth: 112, maxWidth: "min(360px, 100%)" }}
            />
            <SelectFE
              label={t("study.outputs.gems.aggregation")}
              options={options.aggregations}
              value={aggregation ?? ""}
              disabled={aggregation === undefined}
              onChange={({ target }) => select({ aggregation: target.value })}
              size="extra-small"
              slotProps={outputSelectSlots}
              sx={{ minWidth: "min(140px, 100%)", maxWidth: "min(360px, 100%)" }}
            />
            {mcYear !== undefined && (
              <MonteCarloYearField
                key={JSON.stringify([view, location, aggregation])}
                year={mcYear}
                nbYears={nbYears}
                onChange={(mcYear) => select({ mcYear })}
              />
            )}
          </>
        }
      >
        <OutputColumnSearch
          label={t("study.outputs.gems.searchMetrics")}
          tooltip={t("study.outputs.gems.searchMetricsHint")}
          value={searches}
          inputValue={inputSearch}
          onSearchValuesChange={setSearches}
          onInputValueChange={setInputSearch}
        />
        {statistics.length > 0 && (
          <OutputStatisticsFilter
            value={selectedStats ?? statistics}
            options={statistics}
            onChange={(value) => setStats(value.length === statistics.length ? undefined : value)}
          />
        )}
        {(matrix?.isPending || !!result?.columns.length) && (
          <Tooltip title={canFilter ? t("matrix.filter.filterData") : ""}>
            <IconButton
              aria-label={t("matrix.filter.filterData")}
              disabled={!canFilter}
              sx={{ width: 32, height: 32 }}
              aria-description={filter?.active ? t("matrix.filter.active") : undefined}
              onClick={() => (filter ? filter.toggleFilter() : setPendingFilter(selectionKey))}
            >
              <Badge color="primary" variant="dot" invisible={!filter?.active}>
                <FilterListIcon />
              </Badge>
            </IconButton>
          </Tooltip>
        )}
      </OutputToolbar>
      <Box sx={{ flex: 1, minHeight: 0 }}>{renderResult()}</Box>
    </OutputResultsLayout>
  );
}

export default GemsResults;

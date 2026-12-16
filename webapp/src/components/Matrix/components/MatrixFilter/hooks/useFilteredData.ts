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

import { hasFilterValues } from "@/redux/ducks/matrixFilters";
import * as R from "ramda";
import { useMemo } from "react";
import type { TimeFrequencyType } from "../../../shared/types";
import { FILTER_OPERATORS, FILTER_TYPES } from "../constants";
import type { DateInfo, FilterCriteria, FilterOperatorType, FilterState } from "../types";
import { processRowFilters } from "../utils";

interface UseFilteredDataProps {
  filter: Pick<FilterState, "active" | "columnsFilter" | "rowsFilters">;
  datesInfo?: DateInfo[];
  isTimeSeries: boolean;
  timeFrequency?: TimeFrequencyType;
  rowCount: number;
  columnCount: number;
  sourceColumnIndices?: readonly number[];
}

/**
 * Applies operator logic to filter indices based on the specified operator and values
 *
 * @param indices - Array of indices to filter
 * @param operator - The filter operator to apply
 * @param values - Array of values to use for filtering
 * @returns Filtered array of indices
 */
function applyOperator(
  indices: number[],
  operator: FilterOperatorType,
  values: number[],
): number[] {
  if (R.isEmpty(values)) {
    return indices; // When no filter values are specified, return all indices unfiltered
  }

  const predicates: Record<FilterOperatorType, (index: number) => boolean> = {
    [FILTER_OPERATORS.EQUALS]: R.flip(R.includes)(values),
    [FILTER_OPERATORS.GREATER_THAN]: R.gt(R.__, Math.min(...values)),
    [FILTER_OPERATORS.LESS_THAN]: R.lt(R.__, Math.max(...values)),
    [FILTER_OPERATORS.GREATER_EQUAL]: R.gte(R.__, Math.min(...values)),
    [FILTER_OPERATORS.LESS_EQUAL]: R.lte(R.__, Math.max(...values)),
    [FILTER_OPERATORS.RANGE]:
      values.length >= 2
        ? R.both(R.gte(R.__, Math.min(...values)), R.lte(R.__, Math.max(...values)))
        : R.flip(R.includes)(values),
  };

  const predicate = predicates[operator] || predicates[FILTER_OPERATORS.EQUALS];
  return R.filter(predicate, indices);
}

/**
 * Filters column indices based on the column filter configuration
 *
 * @param columnFilter - The column filter configuration containing type, range, list, and operator
 * @param columnCount - The total number of columns in the dataset
 * @returns Array of filtered column indices (0-based)
 */
function filterColumns(columnFilter: FilterState["columnsFilter"], columnCount: number): number[] {
  if (columnFilter.type === FILTER_TYPES.RANGE && columnFilter.range) {
    const { min, max } = columnFilter.range;
    // Generate 0-based indices directly
    const rangeIndices = R.range(Math.max(0, min - 1), Math.min(columnCount, max));
    return rangeIndices;
  }

  if (columnFilter.type === FILTER_TYPES.LIST) {
    const operator = columnFilter.operator || FILTER_OPERATORS.EQUALS;
    const list = columnFilter.list || [];

    // If list is empty, treat as "no filter" - show all columns
    if (list.length === 0) {
      return R.range(0, columnCount);
    }

    // Work with 1-based values for user-facing logic, but return 0-based indices
    const allIndices = R.range(1, columnCount + 1);
    const filteredIndices = applyOperator(allIndices, operator, list);

    // Convert to 0-based and validate bounds
    return R.pipe(
      R.map(R.dec), // Convert to 0-based
      R.filter(R.both(R.gte(R.__, 0), R.lt(R.__, columnCount))),
    )(filteredIndices);
  }

  return [];
}

/**
 * Hook to compute filtered row and column indices based on filter configuration
 *
 * @param props - The configuration object for filtering
 * @param props.filter - The filter state containing active status and filter configurations
 * @param props.filter.active - Whether to apply the filters
 * @param props.filter.columnsFilter - Column selection criteria
 * @param props.filter.rowsFilters - Row selection criteria
 * @param props.datesInfo - Array of dates info for time-based filtering
 * @param props.isTimeSeries - Whether the data represents a time series
 * @param props.timeFrequency - The frequency of the time series data
 * @param props.rowCount - Total number of rows in the dataset
 * @param props.columnCount - Number of columns available to the drawer
 * @param props.sourceColumnIndices - Source indices when the drawer numbers a subset of columns
 * @returns Filter criteria containing arrays of filtered row and column indices
 */
export function useFilteredData({
  filter: { active, columnsFilter, rowsFilters },
  datesInfo,
  isTimeSeries,
  timeFrequency,
  rowCount,
  columnCount,
  sourceColumnIndices,
}: UseFilteredDataProps): FilterCriteria {
  // An empty list selects every row. Opening the drawer or choosing an index
  // type alone should not build a temporal value for every date.
  const activeRows = active && rowsFilters.some(hasFilterValues) ? rowsFilters : undefined;
  const activeDates = activeRows && datesInfo;

  // Keep the two axes independent. A shared cache by both dimensions retained
  // a full row array per search width. Column edits also reran the date filter.
  const rowsIndices = useMemo(() => {
    if (!activeRows) {
      return R.range(0, rowCount);
    }

    return processRowFilters(
      { rowsFilters: activeRows },
      activeDates,
      isTimeSeries,
      timeFrequency,
      rowCount,
    );
  }, [activeRows, activeDates, isTimeSeries, timeFrequency, rowCount]);

  const columnsIndices = useMemo(() => {
    if (!active) {
      return sourceColumnIndices ?? R.range(0, columnCount);
    }

    // The drawer counts visible columns. The grid and operations use source coordinates.
    const positions = filterColumns(columnsFilter, columnCount);

    return sourceColumnIndices ? positions.map((i) => sourceColumnIndices[i]) : positions;
  }, [active, columnsFilter, columnCount, sourceColumnIndices]);

  return useMemo(() => ({ columnsIndices, rowsIndices }), [columnsIndices, rowsIndices]);
}

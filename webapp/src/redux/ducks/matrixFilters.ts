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
  FilterValues,
  MatrixFilterPersistence,
  PersistedMatrixFilters,
  RowFilter,
} from "@/components/Matrix/components/MatrixFilter/types";
import { createAction, createReducer } from "@reduxjs/toolkit";
import type { AppState } from ".";
import { makeActionName } from "../utils";

/** Saved matrix criteria within one study, indexed by row scope and column layout. */
interface MatrixFiltersForStudy {
  rows: Record<string, { filters: RowFilter[]; active?: boolean }>;
  columns: Record<string, { filter: FilterValues; active: boolean }>;
}

type MatrixFiltersState = Record<string, MatrixFiltersForStudy>;

const initialState: MatrixFiltersState = {};
const n = makeActionName("matrixFilters");

export const setMatrixFilters = createAction<
  MatrixFilterPersistence & { filters: PersistedMatrixFilters }
>(n("SET_MATRIX_FILTERS"));

export const resetMatrixFilters = createAction<MatrixFilterPersistence>(n("RESET_MATRIX_FILTERS"));

/**
 * Restore each axis independently. A new layout can inherit the time filter
 * while using its own column defaults. A saved false keeps the shared filter
 * disabled even if the current layout previously had an active column filter.
 *
 * @param state - Redux state.
 * @param state.matrixFilters - In-memory settings grouped by study.
 * @param scope - Keys for the current matrix.
 * @param scope.studyId - Study that owns the filters.
 * @param scope.key - Layout whose column positions match the current grid.
 * @param scope.rowKey - Optional key shared by layouts with compatible time filters.
 * @param defaults - Initial criteria for any axis with no saved settings.
 * @returns Complete filter settings, or undefined if an axis has no settings or defaults.
 */
export function getMatrixFilters(
  { matrixFilters }: Pick<AppState, "matrixFilters">,
  { studyId, key, rowKey = key }: MatrixFilterPersistence,
  defaults?: PersistedMatrixFilters,
): PersistedMatrixFilters | undefined {
  const rows = matrixFilters[studyId]?.rows[rowKey];
  const columns = matrixFilters[studyId]?.columns[key];
  const rowsFilters = rows?.filters ?? defaults?.rowsFilters;
  const columnsFilter = columns?.filter ?? defaults?.columnsFilter;

  if (!rowsFilters || !columnsFilter) {
    return undefined;
  }

  return {
    active: rows?.active ?? columns?.active ?? false,
    rowsFilters,
    columnsFilter,
  };
}

export function hasFilterValues(filter: FilterValues) {
  // Both modes retain their values when switching. Only the selected mode applies.
  const values = filter[filter.type];

  return Array.isArray(values) ? values.length > 0 : values !== undefined;
}

export default createReducer(initialState, (builder) => {
  builder
    .addCase(
      setMatrixFilters,
      (draftState, { payload: { studyId, key, rowKey = key, filters } }) => {
        const { active, rowsFilters, columnsFilter } = filters;
        const hasRowCriteria = rowsFilters.some(hasFilterValues);

        draftState[studyId] ??= { rows: {}, columns: {} };

        // Share the toggle only when a row criterion applies across layouts.
        // A column-only selection must not activate filters on another layout.
        draftState[studyId].rows[rowKey] = {
          filters: rowsFilters,
          active: hasRowCriteria ? active : undefined,
        };

        // Preserve the local toggle for when another layout clears the shared rows.
        draftState[studyId].columns[key] = {
          filter: columnsFilter,
          active: active && (!hasRowCriteria || hasFilterValues(columnsFilter)),
        };
      },
    )
    .addCase(resetMatrixFilters, (draftState, { payload: { studyId, key, rowKey = key } }) => {
      // Other layouts keep their positional column selections.
      delete draftState[studyId]?.rows[rowKey];
      delete draftState[studyId]?.columns[key];
    });
});

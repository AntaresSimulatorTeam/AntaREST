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

interface StudyFilters {
  rows: Record<string, { filters: RowFilter[]; active?: boolean }>;
  columns: Record<string, { filter: FilterValues; active: boolean }>;
}

const initialState: Record<string, StudyFilters> = {};
const n = makeActionName("matrixFilters");

export const setMatrixFilters = createAction<
  MatrixFilterPersistence & { filters: PersistedMatrixFilters }
>(n("SET_MATRIX_FILTERS"));

export const resetMatrixFilters = createAction<MatrixFilterPersistence>(n("RESET_MATRIX_FILTERS"));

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

function hasValues({ type, range, list }: FilterValues) {
  return type === "range" ? Boolean(range) : Boolean(list?.length);
}

export default createReducer(initialState, (builder) => {
  builder
    .addCase(
      setMatrixFilters,
      (draftState, { payload: { studyId, key, rowKey = key, filters } }) => {
        const { active, rowsFilters, columnsFilter } = filters;
        const hasRows = rowsFilters.some(hasValues);

        draftState[studyId] ??= { rows: {}, columns: {} };

        // Share the toggle only when a row criterion applies across layouts.
        draftState[studyId].rows[rowKey] = {
          filters: rowsFilters,
          active: hasRows ? active : undefined,
        };
        draftState[studyId].columns[key] = {
          filter: columnsFilter,
          active: active && (!hasRows || hasValues(columnsFilter)),
        };
      },
    )
    .addCase(resetMatrixFilters, (draftState, { payload: { studyId, key, rowKey = key } }) => {
      delete draftState[studyId]?.rows[rowKey];
      delete draftState[studyId]?.columns[key];
    });
});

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

import type { TimeFrequencyType } from "../../shared/types";
import type { FILTER_OPERATORS, FILTER_TYPES, TIME_INDEXING } from "./constants";

export type FilterType = (typeof FILTER_TYPES)[keyof typeof FILTER_TYPES];
export type FilterOperatorType = (typeof FILTER_OPERATORS)[keyof typeof FILTER_OPERATORS];
export type TimeIndexingType = (typeof TIME_INDEXING)[keyof typeof TIME_INDEXING];

export interface FilterValues {
  type: FilterType;
  range?: { min: number; max: number };
  list?: number[];
  operator?: FilterOperatorType;
}

export interface RowFilter extends FilterValues {
  id: string;
  indexingType: TimeIndexingType;
}

export interface FilterState {
  active: boolean;
  columnsFilter: FilterValues;
  rowsFilters: RowFilter[];
  operation: {
    type: string;
    value: number | undefined;
  };
}

export type PersistedMatrixFilters = Pick<FilterState, "active" | "rowsFilters" | "columnsFilter">;

/**
 * Identifies saved filter settings. The hook adds the time frequency to both
 * keys so switching between hourly and daily matrices preserves each selection.
 */
export interface MatrixFilterPersistence {
  studyId: string;
  /** Logical view and matrix slot. Include the layout when column positions can change. */
  key: string;
  /**
   * Share temporal filters across areas or clusters even when their columns differ.
   * Defaults to key when the same scope applies to both axes.
   */
  rowKey?: string;
}

export interface FilterCriteria {
  columnsIndices: readonly number[];
  rowsIndices: number[];
}

export interface MatrixFilterHandle {
  /** Whether the grid applies the criteria, even when the drawer is closed. */
  active: boolean;
  /** Opens or closes the drawer without changing the active criteria. */
  toggleFilter: () => void;
}

export interface MatrixFilterProps {
  /** Maps positions in the column filter to zero-based indices in the source data. */
  sourceColumnIndices?: readonly number[];
  /** Date at each original row index, independent of how the grid formats its labels. */
  rowDates?: Date[];
  isTimeSeries: boolean;
  timeFrequency?: TimeFrequencyType;
  readOnly?: boolean;
  persistence?: MatrixFilterPersistence;
  ref?: React.Ref<MatrixFilterHandle>;
}

export interface FilterSectionProps {
  filter: FilterState;
  setFilter: React.Dispatch<React.SetStateAction<PersistedMatrixFilters>>;
}

export interface ColumnFilterProps extends FilterSectionProps {
  columnCount: number;
}

export interface DateInfo {
  dayOfYear: number;
  hourOfYear: number;
  dayOfMonth: number;
  week: number;
  month: number; // 1-12
  dayHour: number; // 0-23
  weekday: number; // Monday is 1, Sunday 7
}

export interface RowFilterProps extends FilterSectionProps {
  datesInfo?: DateInfo[];
  timeFrequency?: TimeFrequencyType;
  onAddFilter?: () => void;
  onRemoveFilter?: (id: string) => void;
  filter: FilterState;
  filterId?: string;
  expanded?: boolean;
  onToggleExpanded?: (id: string) => void;
}

export interface OperationsProps {
  filter: FilterState;
  setOperation: React.Dispatch<React.SetStateAction<FilterState["operation"]>>;
  onApplyOperation: () => void;
}

export interface SelectionSummaryProps {
  filteredData: FilterCriteria;
}

export interface TemporalIndexingParams {
  rowFilter: RowFilter;
  datesInfo?: DateInfo[];
  isTimeSeries: boolean;
  timeFrequency?: TimeFrequencyType;
  totalRows: number;
}

export interface TemporalOption {
  value: TimeIndexingType;
  label: string;
}

export interface IndexedValue {
  index: number;
  value: number;
}

export interface SliderMark {
  value: number;
  label: string;
}

export interface TemporalRange {
  min: number;
  max: number;
}

export interface LocalizedTimeLabel {
  value: number;
  label: string;
  shortLabel: string;
}

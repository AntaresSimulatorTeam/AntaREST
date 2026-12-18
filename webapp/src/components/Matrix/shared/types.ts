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

import type { NonEmptyArray } from "@/utils/tsUtils";
import type { BaseGridColumn, EditableGridCell, Item } from "@glideapps/glide-data-grid";
import type { Aggregate, Column, TimeFrequency } from "./constants";

// Derived types
export type ColumnType = (typeof Column)[keyof typeof Column];
export type AggregateType = (typeof Aggregate)[keyof typeof Aggregate];
export type TimeFrequencyType = (typeof TimeFrequency)[keyof typeof TimeFrequency];

export type DateIncrementFunction = (date: Date, amount: number) => Date;
export type FormatFunction = (date: Date, firstWeekSize: number) => string;
export type RowCountSource = "matrixIndex" | "dataLength";

// TODO: replace all accessed matrix arrays `number[][]` by NonEmptyMatrix tuple
// This will force the caller to provide non-empty arrays and make the access type-safe
export type NonEmptyMatrix = NonEmptyArray<NonEmptyArray<number>>;

/**
 * Dates and formatting metadata for the matrix's built-in date column.
 * A custom row header can supply its dates to the filters independently.
 */
export interface DateTimes {
  values: Date[];
  /** Only needed to format legacy week numbers. */
  first_week_size: number;
  level: TimeFrequencyType;
}

export interface TimeSeriesColumnOptions {
  count: number;
  startIndex?: number;
  prefix?: string;
  width?: number;
  editable?: boolean;
  style?: BaseGridColumn["style"];
}

export interface CustomColumnOptions {
  titles: string[] | readonly string[];
  width?: number;
}

export interface DataColumnsConfig {
  isTimeSeries: boolean;
  width?: number;
  count: number;
  customColumns?: string[] | readonly string[];
}

export interface FormatGridNumberOptions {
  value?: number | string;
  maxDecimals?: number;
}

export interface ResizeMatrixParams {
  matrix: number[][];
  newColumnCount: number;
  fillValue?: number;
}

export interface CalculateAggregatesParams {
  matrix: number[][];
  types: AggregateType[];
}

export interface EnhancedGridColumn extends BaseGridColumn {
  id: string;
  title: string;
  width?: number;
  /** Exclude this column from the grid while preserving its source position. */
  hidden?: boolean;
  type: ColumnType;
  editable: boolean;
}

export type ResultColumn = Omit<EnhancedGridColumn, "title"> & {
  title: string[];
};

export interface ResultColumnsOptions {
  titles: string[][];
  width?: number;
}

export type AggregateConfig = AggregateType[] | boolean | "stats" | "all";

export interface MatrixAggregates {
  min: number[];
  max: number[];
  avg: number[];
  total: number[];
}

// Represents data coming from the API
export interface MatrixDataDTO {
  data: number[][];
  columns: number[];
  index: number[];
}

export interface ResultMatrixDTO {
  data: number[][];
  // Each column is represented as a tuple of [variable, unit, statistic]
  columns: Array<[string, string, string]>;
}

// Shape of updates provided by Glide Data Grid
export interface GridUpdate {
  coordinates: Item; // The cell being updated
  value: EditableGridCell;
}

////////////////////////////////////////////////////////////////
// Guards
////////////////////////////////////////////////////////////////

export function isNonEmptyMatrix(data: number[][]): data is NonEmptyMatrix {
  return data.length > 0 && data[0].length > 0;
}

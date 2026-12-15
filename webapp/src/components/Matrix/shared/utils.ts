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

/* eslint-disable camelcase */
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

import type { MatrixIndex } from "@/types/types";
import { measureTextWidth } from "@/utils/domUtils";
import { getCurrentLanguage } from "@/utils/i18nUtils";
import { UTCDate } from "@date-fns/utc";
import type { Item } from "@glideapps/glide-data-grid";
import type { Locale } from "date-fns";
import { enUS, fr } from "date-fns/locale";
import { Decimal } from "decimal.js-light";
import { groupHeaderTheme } from "../styles";
import {
  Aggregate,
  CELL_CONTENT_PADDING,
  CELL_FONT,
  Column,
  HEADER_FONT,
  TIME_FREQUENCY_CONFIG,
} from "./constants";
import type {
  AggregateConfig,
  AggregateType,
  CalculateAggregatesParams,
  CustomColumnOptions,
  DataColumnsConfig,
  DateTimes,
  EnhancedGridColumn,
  FormatGridNumberOptions,
  MatrixAggregates,
  ResizeMatrixParams,
  ResultColumn,
  ResultColumnsOptions,
  TimeFrequencyType,
  TimeSeriesColumnOptions,
} from "./types";

/**
 * Parses a numeric string using US/International conventions:
 * `.` is the decimal separator; `,` and whitespace are thousands separators (stripped).
 *
 * Commas must form a valid thousands grouping — every `,` must be followed by
 * exactly three digits before end-of-string, another `,`, or `.`. Malformed
 * placements (`1234,56`, `0,5`, `12,34.567`) and multi-period strings
 * (`1.234.567`) return `NaN`, so the paste interceptor skips the cell instead
 * of silently corrupting the value.
 *
 * @param raw - The raw numeric string from clipboard or user input.
 * @returns The parsed number, or `NaN` if the string is empty or unparsable.
 */
export function parseClipboardNumber(raw: string): number {
  const cleaned = raw.replace(/\s/g, "");

  if (!cleaned) {
    return NaN;
  }

  // Reject malformed comma placement — every comma must be followed by exactly
  // three digits before the next comma, the decimal point, or end-of-string.
  if (/,(?!\d{3}(?:[,.]|$))/.test(cleaned)) {
    return NaN;
  }

  return Number(cleaned.replace(/,/g, ""));
}

/**
 * Normalize missing numbers for display, copying, and selection statistics.
 *
 * @param value - Matrix cell value, with NaN representing a missing number.
 * @returns The original number or undefined for a missing cell.
 */
export function getGridNumber(value: number | undefined): number | undefined {
  return Number.isNaN(value) ? undefined : value;
}

/**
 * Formats a number for display in a grid cell by adding thousand separators and handling decimals.
 *
 * This function is particularly useful for displaying load factors,
 * which are numbers between 0 and 1. For load factors, a maximum of
 * 6 decimal places should be displayed. For statistics, a maximum of
 * 3 decimal places is recommended.
 *
 * @example
 * ```typescript
 * formatGridNumber({ value: 1234567.89, maxDecimals: 2 }) // "1 234 567.89"
 * formatGridNumber({ value: 0, maxDecimals: 6 }) // "0"
 * formatGridNumber({ value: undefined }) // ""
 * formatGridNumber({ value: NaN }) // ""
 * formatGridNumber({ value: "1234.56", maxDecimals: 1 }) // "1 234.5"
 * ```
 * @param options - The formatting options
 * @param options.value - The number or numeric string to format.
 * @param options.maxDecimals - Maximum number of decimal places to show.
 * @returns A formatted string representation of the number with proper separators.
 */
export function formatGridNumber({ value, maxDecimals = 0 }: FormatGridNumberOptions): string {
  if (value === undefined) {
    return "";
  }

  const numValue = Number(value);

  if (Number.isNaN(numValue)) {
    return "";
  }

  const stringValue = value.toString();
  const dotIndex = stringValue.indexOf(".");
  const hasDecimals = dotIndex !== -1;
  const shouldFormatDecimals =
    hasDecimals && maxDecimals > 0 && stringValue.length - dotIndex - 1 > maxDecimals;

  const formattedValue = shouldFormatDecimals ? numValue.toFixed(maxDecimals) : stringValue;

  const [integerPart, decimalPart] = formattedValue.split(".");

  const formattedInteger = integerPart
    .split("")
    .reverse()
    .reduce((acc, digit, index) => {
      // Intentionally add space as thousand separator
      // Example: "1234567" becomes "1 234 567"
      if (index > 0 && index % 3 === 0) {
        return `${digit} ${acc}`;
      }
      return digit + acc;
    }, "");

  return decimalPart ? `${formattedInteger}.${decimalPart}` : formattedInteger;
}

/**
 * Retrieves the current locale based on the user's language setting.
 *
 * @returns  Returns either the French (fr) or English US (enUS) locale object
 * depending on whether the current language starts with "fr"
 */
export function getLocale(): Locale {
  const lang = getCurrentLanguage();
  return lang?.startsWith("fr") ? fr : enUS;
}

/**
 * Generates row dates for a legacy matrix. Weekly labels use first_week_size
 * to determine how the first week is numbered, including at a year boundary.
 *
 * @param config - Matrix index from the API.
 * @param config.start_date - Start of the first row.
 * @param config.steps - Number of rows to generate.
 * @param config.first_week_size - Number of days in the first week (from 1 to 7).
 * @param config.level - Annual, monthly, weekly, daily or hourly frequency of the rows.
 * @returns UTC row dates and the metadata used for formatting them.
 */
export function generateDateTime({
  start_date,
  steps,
  first_week_size,
  level,
}: MatrixIndex): DateTimes {
  const values = generateRowDates({ startDate: start_date, steps, level });

  return { values, first_week_size, level };
}

/**
 * Generates UTC row dates for a regularly spaced matrix.
 *
 * @param config - Matrix calendar.
 * @param config.startDate - Start of the first row, interpreted as UTC if no offset is supplied.
 * @param config.steps - Number of rows to generate.
 * @param config.level - Time unit of the interval.
 * @param config.stepSize - Number of periods between consecutive rows. Only GEMS calendars
 * currently supply this interval. For example, an hourly calendar with a step of 2 has rows
 * at 00:00, 02:00, 04:00 and so on. Legacy matrices advance one period per row.
 * @returns The UTC start of each row.
 */
export function generateRowDates({
  startDate,
  steps,
  level,
  stepSize = 1,
}: {
  startDate: string;
  steps: number;
  level: TimeFrequencyType;
  stepSize?: number;
}) {
  const { increment } = TIME_FREQUENCY_CONFIG[level];

  /**
   * TIMEZONE DETECTION BUG FIX:
   *
   * Previously, we used a naive approach to detect timezone information:
   *   startDate.includes("Z") || startDate.includes("+") || startDate.includes("-")
   *
   * This caused a critical bug where date strings like "2018-01-01 00:00:00"
   * were incorrectly identified as having timezone info because they contain
   * "-" characters in the date part (2018-01-01).
   *
   * Result: The "Z" suffix wasn't appended, causing dates to be interpreted
   * in local timezone instead of UTC, leading to:
   * - "2018-01-01 00:00:00" → "2017-12-31T23:00:00.000Z" in UTC+1
   * - Display showed "Sun 31 Dec 23:00" instead of "Mon 1 Jan 00:00"
   *
   * SOLUTION:
   * Use a regex that only matches timezone indicators at the END of the string:
   * - /[Z]$/ matches "Z" at the end
   * - /[+-]\d{2}:?\d{2}$/ matches "+HH:MM", "+HHMM", "-HH:MM", "-HHMM" at the end
   *
   * This ensures date separators like "2018-01-01" are not mistaken for timezone info.
   */
  const timezoneRegex = /[Z]$|[+-]\d{2}:?\d{2}$/;
  const hasTimezone = timezoneRegex.test(startDate);

  // Append 'Z' to indicate UTC if no timezone is specified
  const dateStr = hasTimezone ? startDate : `${startDate}Z`;

  const initialDate = new UTCDate(dateStr);

  return Array.from({ length: steps }, (_, index) => increment(initialDate, index * stepSize));
}

/**
 * Generates an array of EnhancedGridColumn objects representing time series data columns.
 *
 * @param options - The options for generating time series columns.
 * @param options.count - The number of time series columns to generate.
 * @param [options.startIndex=1] - The starting index for the time series columns (default is 1).
 * @param [options.prefix="TS"] - The prefix to use for the column titles (default is "TS").
 * @param [options.width=50] - The width of each column (default is 50).
 * @param [options.editable=true] - Whether the columns should be editable (default is true).
 * @param [options.style="normal"] - The style of the columns (default is "normal").
 * @returns An array of EnhancedGridColumn objects representing time series data columns.
 *
 * @example <caption>Usage within a column definition array</caption>
 * const columns = [
 *   { id: "rowHeaders", title: "", type: Column.Text, ... },
 *   { id: "date", title: "Date", type: Column.DateTime, ... },
 *   ...generateTimeSeriesColumns({ count: 60 }),
 *   { id: "min", title: "Min", type: Column.Aggregate, ... },
 *   { id: "max", title: "Max", type: Column.Aggregate, ... },
 *   { id: "avg", title: "Avg", type: Column.Aggregate, ... }
 * ];
 */
export function generateTimeSeriesColumns({
  count,
  startIndex = 1,
  prefix = "TS",
  width,
  editable = true,
  style = "normal",
}: TimeSeriesColumnOptions): EnhancedGridColumn[] {
  return Array.from({ length: count }, (_, index) => ({
    id: `data${startIndex + index}`,
    title: `${prefix} ${startIndex + index}`,
    type: Column.Number,
    style,
    width,
    editable,
  }));
}

/**
 * Generates custom columns for a matrix grid.
 *
 * @param customColumns - An array of strings representing the custom column titles.
 * @param customColumns.titles - The titles of the custom columns.
 * @param customColumns.width - The width of each column.
 * @returns An array of EnhancedGridColumn objects representing the generated custom columns.
 */
export function generateCustomColumns({
  titles,
  width,
}: CustomColumnOptions): EnhancedGridColumn[] {
  return titles.map((title, index) => ({
    id: `custom${index + 1}`,
    title,
    width,
    type: Column.Number,
    editable: true,
  }));
}

/**
 * Generates an array of data columns for a matrix grid.
 *
 * @param config - Configuration object for generating columns
 * @param config.isTimeSeries - A boolean indicating whether to enable time series columns
 * @param config.count - The number of columns to generate
 * @param config.customColumns - An optional array of custom column titles
 * @param config.width - The width of each column
 * @returns An array of EnhancedGridColumn objects representing the generated data columns
 */
export function generateDataColumns({
  isTimeSeries,
  width,
  count,
  customColumns,
}: DataColumnsConfig): EnhancedGridColumn[] {
  // If custom columns are provided, use them
  if (customColumns) {
    return generateCustomColumns({
      titles: customColumns,
      width,
    });
  }

  // Else, generate time series columns if enabled
  if (isTimeSeries) {
    return generateTimeSeriesColumns({
      count,
    });
  }

  return [];
}

/**
 * Determines the aggregate types based on the provided configuration.
 *
 * @param aggregateConfig - The configuration for aggregates.
 * @returns An array of AggregateType.
 */
export function getAggregateTypes(aggregateConfig: AggregateConfig): AggregateType[] {
  if (aggregateConfig === "stats") {
    return [Aggregate.Avg, Aggregate.Min, Aggregate.Max];
  }

  if (aggregateConfig === "all") {
    return [Aggregate.Min, Aggregate.Max, Aggregate.Avg, Aggregate.Total];
  }

  if (Array.isArray(aggregateConfig)) {
    return aggregateConfig;
  }

  return [];
}

export function calculateMatrixAggregates({
  matrix,
  types,
}: CalculateAggregatesParams): Partial<MatrixAggregates> {
  const aggregates: Partial<MatrixAggregates> = {};

  for (const row of matrix) {
    if (types.includes(Aggregate.Min)) {
      aggregates.min ??= [];
      aggregates.min.push(Math.min(...row));
    }

    if (types.includes(Aggregate.Max)) {
      aggregates.max ??= [];
      aggregates.max.push(Math.max(...row));
    }

    if (types.includes(Aggregate.Avg) || types.includes(Aggregate.Total)) {
      const sum = row.reduce((acc, num) => acc.plus(num), new Decimal(0));

      if (types.includes(Aggregate.Avg)) {
        aggregates.avg ??= [];
        aggregates.avg.push(sum.dividedBy(row.length).toNumber());
      }

      if (types.includes(Aggregate.Total)) {
        aggregates.total ??= [];
        aggregates.total.push(sum.toNumber());
      }
    }
  }

  return aggregates;
}

/**
 * Use the same variable label for result headers and search. Append the unit
 * in parentheses only when it contains more than whitespace.
 *
 * @param variable - Variable name, including any breakdown.
 * @param unit - Unit supplied by the result file.
 * @returns A label such as "OV. COST (Euro)" or "OV. COST".
 */
export function formatResultLabel(variable: string, unit?: string) {
  const name = variable.trim();
  const trimmedUnit = unit?.trim();

  return trimmedUnit ? `${name} (${trimmedUnit})` : name;
}

/**
 * Creates grouped columns specifically for result matrices by processing title arrays.
 *
 * This function expects columns with titles in a specific array format [variable, unit, stat]:
 * - Index 0: Variable name (e.g., "OV. COST")
 * - Index 1: Unit (e.g., "Euro", "MW")
 * - Index 2: Statistic type (e.g., "MIN", "MAX", "STD")
 *
 * Example of expected title format:
 * ```typescript
 * {
 *   id: "custom1",
 *   title: ["OV. COST", "Euro", "MIN"],  // [variable, unit, stat]
 *   type: "number",
 *   editable: true
 * }
 * ```
 *
 * !Important: Do not use outside of results matrices.
 * This function relies on array positions to determine meaning.
 * It assumes the API provides data in the correct format:
 * - titles[0] will always be the variable name
 * - titles[1] will always be the unit
 * - titles[2] will always be the statistic type
 * This makes the solution fragile to API changes.
 *
 * @param columns - Result columns and any plain columns such as the date column
 * @param isDarkMode - Boolean flag based on the theme to switch columns group headers color
 * @returns Array of EnhancedGridColumn objects with grouping applied
 * @example
 * ```typescript
 * // Input columns
 * const columns = [
 *   { id: "col1", title: ["OV. COST", "Euro", "MIN"], type: "number", editable: true },
 *   { id: "col2", title: ["OV. COST", "Euro", "MAX"], type: "number", editable: true }
 * ];
 * // Both columns will be grouped under "OV. COST (Euro)"
 * ```
 */
export function groupResultColumns(
  columns: Array<EnhancedGridColumn | ResultColumn>,
  isDarkMode: boolean,
): EnhancedGridColumn[] {
  // First build the grouped columns. The date column already has a plain title.
  const result = columns.map((column): EnhancedGridColumn => {
    const titles = Array.isArray(column.title) ? column.title : [column.title];

    // Extract the components of a result column in the order supplied by the API.
    // [0]: Variable name (e.g., "OV. COST")
    // [1]: Unit (e.g., "Euro")
    // [2]: Statistic type (e.g., "MIN", "MAX", "STD")
    const [variable = "", unit, statistic] = titles.map(String);
    const title = formatResultLabel(variable, unit);
    const stat = statistic?.trim();

    // If no stats, it does not make sense to group columns
    if (!stat) {
      return {
        ...column,
        title,
      };
    }

    return {
      ...column,
      group: title, // Group header title
      title: stat.toLowerCase(), // Statistic sub-column title
      themeOverride: isDarkMode ? groupHeaderTheme.dark : groupHeaderTheme.light,
    };
  });

  return fitResultGroupHeaders(result);
}

/**
 * Glide draws a group header across the combined widths of its visible statistics.
 * Short titles like "exp" and "std" auto-size to about 40–50 px. When filtering
 * leaves only one or two of them, the group name can get clipped. Recompute the
 * minimum width from the group label each time the visible columns change.
 *
 * @param columns - Visible result columns in display order.
 * @returns The columns with enough combined width for each group header.
 */
export function fitResultGroupHeaders(columns: EnhancedGridColumn[]) {
  const APPROX_CHAR_WIDTH = 8; // Pixels per character at bold 11px Inter (headerFontStyle).
  const GROUP_HEADER_PADDING = 16; // Two 8 px cellHorizontalPadding margins.
  // Leave short group headers with many sub-columns to Glide's auto-sizing.
  const MIN_AUTO_COL_WIDTH = 50;

  // Count the visible sub-columns that share each header.
  const counts = new Map<string, number>();

  for (const { group } of columns) {
    if (group) {
      counts.set(group, (counts.get(group) ?? 0) + 1);
    }
  }

  if (!counts.size) {
    return columns;
  }

  // Divide the required header width among the remaining statistics.
  return columns.map((column) => {
    if (!column.group) {
      return column;
    }

    const groupWidth = column.group.length * APPROX_CHAR_WIDTH + GROUP_HEADER_PADDING;
    const visibleStats = counts.get(column.group) ?? 1;
    const minWidth = Math.ceil(groupWidth / visibleStats);

    // Skip when auto-sizing or a wider numeric value already covers the label.
    if (minWidth <= Math.max(MIN_AUTO_COL_WIDTH, column.width ?? 0)) {
      return column;
    }

    return { ...column, width: minWidth };
  });
}

/**
 * Generates an array of ResultColumn objects from a 2D array of column titles.
 * Each title array should follow the format [variable, unit, stat] as used in result matrices.
 * This function is designed to work in conjunction with groupResultColumns()
 * to create properly formatted and grouped result matrix columns.
 *
 * @param titles - 2D array of string arrays, where each inner array contains:
 *   - [0]: Variable name (e.g., "OV. COST")
 *   - [1]: Unit (e.g., "Euro", "MW")
 *   - [2]: Statistic type (e.g., "MIN", "MAX", "STD")
 * @param width - The width of each column
 * @returns Array of ResultColumn objects ready for use in result matrices
 * @see groupResultColumns - Use this function to apply grouping to the generated columns
 */

export function generateResultColumns({ titles, width }: ResultColumnsOptions): ResultColumn[] {
  return titles.map((title, index) => ({
    id: `custom${index + 1}`,
    title,
    type: Column.Number,
    width,
    editable: false,
  }));
}

/**
 * Resizes each row of the given matrix to the specified number of columns.
 *
 * For each row in the matrix:
 * - If the row has fewer columns than the target count, new columns are appended with the provided fill value.
 * - If the row has more columns than the target count, the row is truncated to the target count.
 *
 * @param params - The parameters for resizing the matrix.
 * @param params.matrix - The original matrix to resize, where each row is a non-empty array.
 * @param params.newColumnCount - The desired number of columns for each row.
 * @param [params.fillValue=0] - The value to fill in new columns if the row needs to be extended. Defaults to 0.
 * @returns A new matrix where every row has exactly `newColumnCount` columns.
 */
export function resizeMatrix({ matrix, newColumnCount, fillValue = 0 }: ResizeMatrixParams) {
  return matrix.map((row) => {
    const currentColumnCount = row.length;

    // Add new columns
    if (newColumnCount > currentColumnCount) {
      return row.concat(Array(newColumnCount - currentColumnCount).fill(fillValue));
    }

    // Otherwise remove the extra columns
    if (newColumnCount < currentColumnCount) {
      return row.slice(0, newColumnCount);
    }

    return row;
  });
}

/**
 * Computes which columns need to grow to fit pasted content.
 * Handles both data (Column.Number) and aggregate (Column.Aggregate) columns.
 *
 * @param newData - The updated matrix data after a paste operation.
 * @param columns - The list of grid columns to evaluate for width updates.
 * @param gridToData - A function that maps a grid cell position to its corresponding data position.
 * @returns A map of column id → required width for columns that need to grow.
 */
export function computeColumnWidths(
  newData: number[][],
  columns: readonly EnhancedGridColumn[],
  gridToData: (item: Item) => Item | null,
): Map<string, number> {
  const updates = new Map<string, number>();

  const aggregateTypes = columns
    .filter(
      (col): col is EnhancedGridColumn & { id: AggregateType } => col.type === Column.Aggregate,
    )
    .map((col) => col.id);

  const aggregates =
    aggregateTypes.length > 0
      ? calculateMatrixAggregates({ matrix: newData, types: aggregateTypes })
      : null;

  for (let colIdx = 0; colIdx < columns.length; colIdx++) {
    const col = columns[colIdx];
    let values: number[];
    let maxDecimals: number;

    if (col.type === Column.Number) {
      const mapped = gridToData([colIdx, 0]);
      if (mapped === null) {
        continue;
      }

      const dataCol = mapped[0];
      if (dataCol >= (newData[0]?.length ?? 0)) {
        continue;
      }

      values = newData.map((row) => row[dataCol]);
      maxDecimals = 6;
    } else if (col.type === Column.Aggregate && aggregates) {
      values = aggregates[col.id as keyof MatrixAggregates] ?? [];
      maxDecimals = 3;
    } else {
      continue;
    }

    let maxContentWidth = 0;
    for (const value of values) {
      if (!Number.isFinite(value)) {
        continue;
      }

      const display = formatGridNumber({ value, maxDecimals });
      maxContentWidth = Math.max(maxContentWidth, measureTextWidth(display, CELL_FONT));
    }

    if (maxContentWidth === 0) {
      continue;
    }

    const neededWidth = Math.ceil(maxContentWidth) + CELL_CONTENT_PADDING;
    // For auto-sized columns use header text width as effective current width so we
    // only grow, never shrink, a column whose header is already wider.
    const effectiveCurrentWidth =
      col.width ?? Math.ceil(measureTextWidth(col.title, HEADER_FONT)) + CELL_CONTENT_PADDING;

    if (neededWidth > effectiveCurrentWidth) {
      updates.set(col.id, neededWidth);
    }
  }

  return updates;
}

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

import {
  CELL_CONTENT_PADDING,
  CELL_FONT,
  Column,
  HEADER_FONT,
  MIN_AUTO_COL_WIDTH,
} from "@/components/Matrix/shared/constants";
import type { EnhancedGridColumn } from "@/components/Matrix/shared/types";
import {
  formatGridNumber,
  formatResultLabel,
  generateResultColumns,
  groupResultColumns,
} from "@/components/Matrix/shared/utils";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { measureTextWidth } from "@/utils/domUtils";
import { isSearchMatching } from "@/utils/stringUtils";
import type { getResultCalendar } from "./utils";

export interface ResultGrid {
  index: GemsViewMatrix["index"];
  /** Full layout from the API, independent of the current search. */
  sourceColumns: GemsViewMatrix["columns"];
  /** Source positions after toolbar filtering. Undefined shows all, an empty list shows none. */
  columnIndices?: number[];
  columns: EnhancedGridColumn[];
  data: number[][];
  /** Absent for undated results. The labels and filter dates describe the same rows. */
  calendar?: ReturnType<typeof getResultCalendar>;
}

/**
 * Map visible columns to their source positions without copying matrix rows.
 *
 * @param columns - Metrics in API order.
 * @param searches - Match any term against the metric label and unit.
 * @param selectedStats - Omit to keep all statistics. Columns without a statistic
 * always pass this filter.
 * @returns Zero-based source indices in display order, or an empty array if none match.
 */
export function getMatchingColumnIndices(
  columns: GemsViewMatrix["columns"],
  searches: string[],
  selectedStats?: string[],
) {
  const indices: number[] = [];

  columns.forEach(([metric, unit, stat], i) => {
    if (stat && selectedStats && !selectedStats.includes(stat)) {
      return;
    }

    if (!searches.length || isSearchMatching(searches, formatResultLabel(metric, unit))) {
      indices.push(i);
    }
  });

  return indices;
}

interface ColumnWidthHint {
  magnitude: number;
  negative: boolean;
  fractional: boolean;
}

// Measure once per column, reserving room for the grid's six fractional digits.
function getValueWidth({ magnitude, negative, fractional }: ColumnWidthHint) {
  const value = Math.ceil(magnitude) * (negative ? -1 : 1);
  const integer = formatGridNumber({ value }).replace(/\d/g, "0");
  const text = fractional ? `${integer}.000000` : integer;

  return Math.ceil(measureTextWidth(text, CELL_FONT)) + CELL_CONTENT_PADDING;
}

/**
 * Collect width hints and normalize missing values together, once per matrix.
 * The query owns the source rows. Searching or toggling statistics must only
 * change column positions, even when the result contains thousands of rows.
 *
 * @param matrix - Validated result returned by the view query.
 * @param matrix.index - Calendar shared by all metrics.
 * @param matrix.columns - Metric, unit and statistic in source order.
 * @param matrix.data - One row per period, with null for missing results.
 * @returns Numeric rows and minimum value widths, both in source order.
 */
export function prepareResultMatrix({ index, columns, data }: GemsViewMatrix) {
  const widthHints = columns.map(() => ({ magnitude: 0, negative: false, fractional: false }));
  const values = data.map((row) => {
    let normalizedRow: typeof row | undefined;

    for (let i = 0; i < row.length; i++) {
      const value = row[i];

      // The grid uses NaN for missing cells. Only copy rows that need a replacement.
      if (value === null) {
        normalizedRow ??= row.slice();
        normalizedRow[i] = Number.NaN;
        continue;
      }

      const hint = widthHints[i];
      hint.magnitude = Math.max(hint.magnitude, Math.abs(value));
      hint.negative ||= value < 0;
      hint.fractional ||= !Number.isInteger(value);
    }

    // Every null has been replaced in the copy, leaving dense query rows untouched.
    return (normalizedRow ?? row) as number[];
  });

  return { index, columns, valueWidths: widthHints.map(getValueWidth), data: values };
}

export function getResultGrid(
  { index, columns, valueWidths, data }: ReturnType<typeof prepareResultMatrix>,
  isDarkMode: boolean,
  calendar: ResultGrid["calendar"],
): ResultGrid {
  const gridColumns = groupResultColumns(generateResultColumns({ titles: columns }), isDarkMode);

  for (const [i, column] of gridColumns.entries()) {
    const headerWidth =
      Math.ceil(measureTextWidth(column.title, HEADER_FONT)) + CELL_CONTENT_PADDING;
    column.width = Math.max(column.width ?? MIN_AUTO_COL_WIDTH, headerWidth, valueWidths[i]);
  }

  if (calendar) {
    gridColumns.unshift({
      id: "date",
      type: Column.Text,
      title: calendar.title,
      editable: false,
      width: calendar.width,
    });
  }

  return { calendar, index, columns: gridColumns, sourceColumns: columns, data };
}

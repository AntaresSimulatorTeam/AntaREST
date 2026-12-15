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
  TimeFrequency,
} from "@/components/Matrix/shared/constants";
import type { DateTimes, EnhancedGridColumn } from "@/components/Matrix/shared/types";
import {
  formatGridNumber,
  formatResultLabel,
  generateResultColumns,
  generateRowDates,
  groupResultColumns,
} from "@/components/Matrix/shared/utils";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { measureTextWidth } from "@/utils/domUtils";
import { isSearchMatching } from "@/utils/stringUtils";

export interface ResultGrid {
  index: GemsViewMatrix["index"];
  sourceColumns: GemsViewMatrix["columns"];
  columns: EnhancedGridColumn[];
  data: number[][];
  dateTime?: DateTimes;
  rowHeaders?: string[];
}

const periods = {
  hour: { level: TimeFrequency.Hourly, length: 16 },
  day: { level: TimeFrequency.Daily, length: 10 },
  week: { level: TimeFrequency.Weekly, length: 10 },
  month: { level: TimeFrequency.Monthly, length: 7 },
  year: { level: TimeFrequency.Annual, length: 4 },
};

function getRowDates({ startDate, steps, stepSize, timeGranularity }: GemsViewMatrix["index"]) {
  if (startDate === null) {
    return;
  }

  const { level, length } = periods[timeGranularity];
  const values = generateRowDates({ startDate, steps, level, stepSize });
  const rowHeaders = values.map((date) => date.toISOString().slice(0, length).replace("T", " "));

  return { dateTime: { values, level }, rowHeaders };
}

export function getMatchingColumnIndices(
  columns: GemsViewMatrix["columns"],
  searches: string[],
  selectedStats?: string[],
) {
  return columns.flatMap(([metric, unit, stat], i) => {
    const matchesSearch =
      !searches.length || isSearchMatching(searches, formatResultLabel(metric, unit));
    const matchesStat = !stat || !selectedStats || selectedStats.includes(stat);

    return matchesSearch && matchesStat ? [i] : [];
  });
}

// Measure once per column, reserving room for the grid's six fractional digits.
function getValueWidth(data: GemsViewMatrix["data"], column: number) {
  let magnitude = 0;
  let negative = false;
  let fractional = false;

  for (const row of data) {
    const value = row[column] ?? 0;
    magnitude = Math.max(magnitude, Math.abs(value));
    negative ||= value < 0;
    fractional ||= !Number.isInteger(value);
  }

  const value = negative ? -Math.ceil(magnitude) : Math.ceil(magnitude);
  const integer = formatGridNumber({ value }).replace(/\d/g, "0");
  const text = fractional ? `${integer}.000000` : integer;

  return Math.ceil(measureTextWidth(text, CELL_FONT)) + CELL_CONTENT_PADDING;
}

export function prepareResultMatrix({ index, columns, data }: GemsViewMatrix) {
  const dates = getRowDates(index);
  const valueWidths = columns.map((_, i) => getValueWidth(data, i));

  // The numeric grid uses NaN for missing cells. Reuse dense rows from the query cache.
  const values = data.map((row) =>
    row.every((value): value is number => value !== null)
      ? row
      : row.map((value) => value ?? Number.NaN),
  );

  return { dates, index, columns, valueWidths, data: values };
}

export function getResultGrid(
  { index, columns, valueWidths, data, dates }: ReturnType<typeof prepareResultMatrix>,
  matchingColumnIndices: number[],
  isDarkMode: boolean,
  dateTitle: string,
): ResultGrid {
  if (!matchingColumnIndices.length) {
    return { index, columns: [], sourceColumns: [], data: [] };
  }

  const showAll = matchingColumnIndices.length === columns.length;
  const sourceColumns = showAll ? columns : matchingColumnIndices.map((i) => columns[i]);
  const gridColumns = groupResultColumns(
    generateResultColumns({ titles: sourceColumns }),
    isDarkMode,
  );

  for (const [i, column] of gridColumns.entries()) {
    const valueWidth = valueWidths[matchingColumnIndices[i]];
    const headerWidth =
      Math.ceil(measureTextWidth(column.title, HEADER_FONT)) + CELL_CONTENT_PADDING;
    column.width = Math.max(column.width ?? 50, headerWidth, valueWidth);
  }

  if (dates) {
    gridColumns.unshift({
      id: "date",
      type: Column.Text,
      title: dateTitle,
      editable: false,
      width: index.timeGranularity === "hour" ? 148 : 108,
    });
  }

  const values = showAll ? data : data.map((row) => matchingColumnIndices.map((i) => row[i]));

  return { ...dates, index, columns: gridColumns, sourceColumns, data: values };
}

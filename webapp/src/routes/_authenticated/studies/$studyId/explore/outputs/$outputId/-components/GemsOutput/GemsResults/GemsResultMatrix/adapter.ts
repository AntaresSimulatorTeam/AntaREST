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

import { Column, TimeFrequency } from "@/components/Matrix/shared/constants";
import type { EnhancedGridColumn } from "@/components/Matrix/shared/types";
import {
  formatGridNumber,
  generateDateTime,
  generateResultColumns,
  groupResultColumns,
} from "@/components/Matrix/shared/utils";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { measureTextWidth } from "@/utils/domUtils";
import { isSearchMatching } from "@/utils/stringUtils";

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
  // GEMS uses period starts. The legacy week-number formatter is not used.
  const dateTime = generateDateTime(
    { start_date: startDate, steps, level, first_week_size: 4 },
    stepSize,
  );
  const rowHeaders = dateTime.values.map((date) =>
    date.toISOString().slice(0, length).replace("T", " "),
  );

  return { dateTime, rowHeaders };
}

export function filterColumns(
  matrix: GemsViewMatrix,
  searches: string[],
  stats?: string[],
): GemsViewMatrix {
  // As in the legacy viewer, an empty statistics selection includes all statistics.
  if (!searches.length && !stats?.length) {
    return matrix;
  }

  const indices = matrix.columns.flatMap(([metric, unit, stat], i) => {
    const label = unit ? `${metric} (${unit})` : metric;
    const matchesSearch = !searches.length || isSearchMatching(searches, label);
    const matchesStat = !stat || !stats?.length || stats.includes(stat);

    return matchesSearch && matchesStat ? [i] : [];
  });

  if (indices.length === matrix.columns.length) {
    return matrix;
  }

  if (!indices.length) {
    return { index: { ...matrix.index, startDate: null, steps: 0 }, columns: [], data: [] };
  }

  return {
    index: matrix.index,
    columns: indices.map((i) => matrix.columns[i]),
    data: matrix.data.map((row) => indices.map((i) => row[i])),
  };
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

  return Math.ceil(measureTextWidth(text, "13px Inter, sans-serif")) + 20;
}

export function getResultGrid(
  { index, columns, data }: GemsViewMatrix,
  isDarkMode: boolean,
  dateTitle: string,
) {
  const dates = getRowDates(index);
  const gridColumns: EnhancedGridColumn[] = groupResultColumns(
    generateResultColumns({ titles: columns }),
    isDarkMode,
  );

  for (const [i, column] of gridColumns.entries()) {
    const valueWidth = getValueWidth(data, i);
    const headerWidth = measureTextWidth(column.title, "bold 11px Inter, sans-serif") + 20;
    column.width = Math.max(column.width ?? 50, Math.ceil(headerWidth), valueWidth);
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

  // The numeric grid uses NaN for missing cells. Reuse dense rows from the query cache.
  const values = data.map((row) =>
    row.every((value): value is number => value !== null)
      ? row
      : row.map((value) => value ?? Number.NaN),
  );

  return { ...dates, columns: gridColumns, data: values };
}

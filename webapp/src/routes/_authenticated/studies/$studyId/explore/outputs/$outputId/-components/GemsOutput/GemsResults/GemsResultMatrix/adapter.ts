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
  generateDateTime,
  generateResultColumns,
  groupResultColumns,
} from "@/components/Matrix/shared/utils";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";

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

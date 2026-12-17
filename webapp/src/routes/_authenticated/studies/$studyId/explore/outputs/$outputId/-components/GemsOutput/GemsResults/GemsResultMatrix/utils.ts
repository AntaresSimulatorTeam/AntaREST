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

import { TIME_FREQUENCY_CONFIG, TimeFrequency } from "@/components/Matrix/shared/constants";
import type { TimeFrequencyType } from "@/components/Matrix/shared/types";
import { formatWeekNumber, generateRowDates, getLocale } from "@/components/Matrix/shared/utils";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { getWeekFromDayOfYear } from "@/utils/date/dateUtils";
import { format, getDayOfYear, isSameYear } from "date-fns";

const DEFAULT_DATE_WIDTH = 108;
const HOURLY_DATE_WIDTH = 148;
const EXTRA_YEAR_WIDTH = 44;

const GEMS_TIME_FREQUENCIES = {
  hour: TimeFrequency.Hourly,
  day: TimeFrequency.Daily,
  week: TimeFrequency.Weekly,
  month: TimeFrequency.Monthly,
  year: TimeFrequency.Annual,
} as const;

// Unlike a single legacy annual result, a GEMS view can span several years.
const MULTI_YEAR_FORMATS = {
  [TimeFrequency.Hourly]: "EEE d MMM yyyy HH:mm",
  [TimeFrequency.Daily]: "EEE d MMM yyyy",
  [TimeFrequency.Monthly]: "MMM yyyy",
  [TimeFrequency.Annual]: "yyyy",
} as const;

function getRowFormatter(level: TimeFrequencyType, spansYears: boolean) {
  if (level === TimeFrequency.Weekly) {
    // GEMS supplies period starts without the legacy first_week_size. Match
    // the filter's seven-day periods from January 1, including at New Year.
    return (date: Date) => {
      const week = formatWeekNumber(getWeekFromDayOfYear(getDayOfYear(date)));

      return spansYears ? `${week} ${format(date, "yyyy")}` : week;
    };
  }

  if (!spansYears) {
    return TIME_FREQUENCY_CONFIG[level].format;
  }

  const pattern = MULTI_YEAR_FORMATS[level];
  const options = { locale: getLocale() };

  return (date: Date) => format(date, pattern, options);
}

/**
 * Build the date column and filter dates from the same sequence of period starts.
 *
 * @param index - Time index of the unfiltered result.
 * @param index.startDate - First period start, or null for empty or undated results.
 * @param index.steps - Number of rows.
 * @param index.stepSize - Number of periods between rows.
 * @param index.timeGranularity - Unit of each period.
 * @param title - Localized date column heading.
 * @returns The calendar, or undefined when the result has no dates.
 */
export function getResultCalendar(
  { startDate, steps, stepSize, timeGranularity }: GemsViewMatrix["index"],
  title: string,
) {
  if (startDate === null) {
    return;
  }

  const level = GEMS_TIME_FREQUENCIES[timeGranularity];

  // Legacy matrices advance one period per row. GEMS supplies the interval,
  // so labels and filters must both use the dates generated with that step.
  const dates = generateRowDates({ startDate, steps, level, stepSize });

  // A month filter can leave two rows both labelled "Jan". Use the original
  // calendar span so the labels stay distinct as the displayed rows change.
  const spansYears = steps > 1 && !isSameYear(dates[0], dates[steps - 1]);
  const rowHeaders = dates.map(getRowFormatter(level, spansYears));

  // Month and week labels already fit a year within the default date width.
  const baseWidth = level === TimeFrequency.Hourly ? HOURLY_DATE_WIDTH : DEFAULT_DATE_WIDTH;
  const needsYearSpace =
    spansYears && (level === TimeFrequency.Hourly || level === TimeFrequency.Daily);
  const width = needsYearSpace ? baseWidth + EXTRA_YEAR_WIDTH : baseWidth;

  return { title, dates, level, rowHeaders, width };
}

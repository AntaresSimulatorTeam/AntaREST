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

import i18n from "@/i18n";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { act, renderHook } from "@testing-library/react";
import { getResultCalendar } from "../calendar";
import useResultGrid from "../useResultGrid";

vi.mock("@/utils/domUtils", () => ({ measureTextWidth: (text: string) => text.length * 7 }));

const matrix: GemsViewMatrix = {
  index: { startDate: "2026-03-29T00:00:00", timeGranularity: "hour", stepSize: 2, steps: 3 },
  columns: [["storage / LEVELS", "MWh", ""]],
  data: [[0], [null], [12]],
};

test("aligns dated values and filters across missing cells and multi-hour steps", () => {
  const { result } = renderHook(() => useResultGrid(matrix, []));
  const grid = result.current;

  expect(grid?.calendar?.rowHeaders).toEqual([
    "Sun 29 Mar 00:00",
    "Sun 29 Mar 02:00",
    "Sun 29 Mar 04:00",
  ]);
  expect(grid?.calendar?.dates[2].getHours()).toBe(4);
  expect(grid?.columns.map(({ title }) => title)).toEqual([
    i18n.t("global.date"),
    "storage / LEVELS (MWh)",
  ]);
  expect(grid?.data).toEqual([[0], [Number.NaN], [12]]);
  expect(grid?.data[0]).toBe(matrix.data[0]);
  expect(matrix.data[1]).toEqual([null]);
});

test.each([
  ["2018-01-01T00:00:00", "Mon 1 Jan 00:00", "lun. 1 janv. 00:00"],
  ["2025-12-31T22:00:00", "Wed 31 Dec 2025 22:00", "mer. 31 déc. 2025 22:00"],
])(
  "updates localized labels on an open matrix starting at %s",
  async (startDate, english, french) => {
    const language = i18n.language;

    onTestFinished(async () => {
      await i18n.changeLanguage(language);
    });

    const index = { ...matrix.index, startDate };
    const results = { ...matrix, index };
    const { result } = renderHook(() => useResultGrid(results, []));

    expect(result.current?.calendar?.rowHeaders[0]).toBe(english);

    await act(async () => {
      await i18n.changeLanguage("fr");
    });

    expect(result.current?.calendar?.rowHeaders[0]).toBe(french);
  },
);

test("labels multi-week periods with the filter's week numbers across the year boundary", () => {
  const calendar = getResultCalendar(
    { ...matrix.index, startDate: "2025-12-29T00:00:00", timeGranularity: "week" },
    "Date",
  );

  expect(calendar?.rowHeaders).toEqual([
    "global.time.weekShort 52 2025",
    "global.time.weekShort 02 2026",
    "global.time.weekShort 04 2026",
  ]);
  expect(calendar?.dates[1].toISOString()).toBe("2026-01-12T00:00:00.000Z");
});

test.each([
  ["hour", 24 * 365, "Wed 1 Jan 2025 00:00", "Thu 1 Jan 2026 00:00"],
  ["day", 365, "Wed 1 Jan 2025", "Thu 1 Jan 2026"],
  ["month", 12, "Jan 2025", "Jan 2026"],
] as const)(
  "distinguishes the same %s in different years",
  (timeGranularity, stepSize, first, second) => {
    const calendar = getResultCalendar(
      { startDate: "2025-01-01T00:00:00", steps: 2, timeGranularity, stepSize },
      "Date",
    );

    expect(calendar?.rowHeaders).toEqual([first, second]);
  },
);

test("keeps annual rows distinguishable when a view covers multiple years", () => {
  const calendar = getResultCalendar({ ...matrix.index, timeGranularity: "year" }, "Date");

  expect(calendar?.rowHeaders).toEqual(["2026", "2028", "2030"]);
});

test("keeps the correct amount fully visible when isolating a metric and statistic", () => {
  const profit = 281445078.54993474;
  const results: GemsViewMatrix = {
    index: { ...matrix.index, steps: 1, timeGranularity: "year" },
    columns: [
      ["LOAD", "MW", "exp"],
      ["PROFIT ", " Euro ", "exp"],
      ["PROFIT", "Euro", "max"],
    ],
    data: [[12, profit, null]],
  };

  const { result, rerender } = renderHook((search) => useResultGrid(results, [search], ["exp"]), {
    initialProps: "pro",
  });
  const grid = result.current;
  const profitColumn = grid?.columns[2];

  expect(profitColumn).toMatchObject({ group: "PROFIT (Euro)", title: "exp" });
  expect(profitColumn?.width).toBeGreaterThanOrEqual("281 445 078.549935".length * 7 + 16);
  expect(grid?.columnIndices).toEqual([1]);
  expect(grid?.data).toEqual([[12, profit, Number.NaN]]);

  rerender("profit (euro)");

  expect(result.current?.columnIndices).toBe(grid?.columnIndices);

  rerender("load");

  expect(result.current?.columnIndices).toEqual([0]);
  expect(result.current?.columns).toBe(grid?.columns);
  expect(result.current?.data).toBe(grid?.data);
  expect(result.current?.calendar).toBe(grid?.calendar);
});

test("keeps an undated statistic without inventing a date column", () => {
  const results: GemsViewMatrix = {
    index: { ...matrix.index, startDate: null, steps: 1, timeGranularity: "year" },
    columns: [["CASHFLOW", "Euro", "exp"]],
    data: [[35]],
  };

  const { result } = renderHook(() => useResultGrid(results, []));

  expect(result.current?.calendar).toBeUndefined();
  expect(result.current?.columns).toMatchObject([
    { group: "CASHFLOW (Euro)", title: "exp", editable: false },
  ]);
  expect(result.current?.data).toEqual([[35]]);
});

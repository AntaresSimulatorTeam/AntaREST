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

import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { renderHook } from "@testing-library/react";
import { getResultGrid, prepareResultMatrix } from "../adapter";
import useResultGrid from "../useResultGrid";

vi.mock("@/utils/domUtils", () => ({ measureTextWidth: (text: string) => text.length * 7 }));

const matrix: GemsViewMatrix = {
  index: { startDate: "2026-03-29T00:00:00", timeGranularity: "hour", stepSize: 2, steps: 3 },
  columns: [["storage / LEVELS", "MWh", ""]],
  data: [[0], [null], [12]],
};

test("aligns dated values and filters across missing cells and multi-hour steps", () => {
  const grid = getResultGrid(prepareResultMatrix(matrix), [0], false, "Date");

  expect(grid.calendar?.rowHeaders).toEqual([
    "2026-03-29 00:00",
    "2026-03-29 02:00",
    "2026-03-29 04:00",
  ]);
  expect(grid.calendar?.dates[2].getHours()).toBe(4);
  expect(grid.columns.map(({ title }) => title)).toEqual(["Date", "storage / LEVELS (MWh)"]);
  expect(grid.data).toEqual([[0], [Number.NaN], [12]]);
});

test("labels multi-week periods by their start date across the year boundary", () => {
  const results: GemsViewMatrix = {
    ...matrix,
    index: { ...matrix.index, startDate: "2025-12-29T00:00:00", timeGranularity: "week" },
  };

  const grid = getResultGrid(prepareResultMatrix(results), [0], false, "Date");

  expect(grid.calendar?.rowHeaders).toEqual(["2025-12-29", "2026-01-12", "2026-01-26"]);
  expect(grid.calendar?.dates[1].toISOString()).toBe("2026-01-12T00:00:00.000Z");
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

  expect(grid?.columns[1]).toMatchObject({ group: "PROFIT (Euro)", title: "exp" });
  expect(grid?.columns[1].width).toBeGreaterThanOrEqual("281 445 078.549935".length * 7 + 16);
  expect(grid?.sourceColumns).toEqual([results.columns[1]]);
  expect(grid?.data).toEqual([[profit]]);

  rerender("profit (euro)");

  expect(result.current?.data).toBe(grid?.data);

  rerender("load");

  expect(result.current?.data).toEqual([[12]]);
  expect(result.current?.calendar).toBe(grid?.calendar);
});

test("keeps an undated statistic without inventing a date column", () => {
  const results: GemsViewMatrix = {
    index: { ...matrix.index, startDate: null, steps: 1, timeGranularity: "year" },
    columns: [["CASHFLOW", "Euro", "exp"]],
    data: [[35]],
  };

  const grid = getResultGrid(prepareResultMatrix(results), [0], false, "Date");

  expect(grid.calendar).toBeUndefined();
  expect(grid.columns).toMatchObject([{ group: "CASHFLOW (Euro)", title: "exp", editable: false }]);
  expect(grid.data).toEqual([[35]]);
});

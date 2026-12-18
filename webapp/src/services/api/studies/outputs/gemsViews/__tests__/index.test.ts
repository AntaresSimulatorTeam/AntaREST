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

import client from "@/services/api/client";
import { AxiosError } from "axios";
import { ZodError } from "zod";
import { getGemsViewMatrix, getGemsViews, materializeGemsViews } from "..";
import type { GemsViewMatrixParams } from "../types";

vi.mock("@/services/api/client", () => ({ default: { get: vi.fn(), post: vi.fn() } }));

const output = { studyId: "study-1", outputId: "output-1" };
const views = [{ taxonomy: "balance", viewIds: {} }];
const selection: GemsViewMatrixParams = {
  ...output,
  viewId: "storage #1",
  metricLocation: "area3_node",
  timeGranularity: "hour",
};
const index = { startDate: "2026-01-01T00:00:00", steps: 2, timeGranularity: "hour", stepSize: 2 };
const columns = [["storage / LEVELS", "MWh", ""]];

function httpError(status: number, data?: object) {
  return Object.assign(new AxiosError(`HTTP ${status}`), { response: { status, data } });
}

test.each([
  ["ready", { data: views }, { status: "READY", views }],
  [
    "in progress",
    httpError(404, { status: "IN_PROGRESS", task_id: "task-1" }),
    { status: "IN_PROGRESS", taskId: "task-1" },
  ],
  ["not prepared", httpError(404, { status: "NOT_FOUND", task_id: null }), { status: "NOT_FOUND" }],
  ["plain 404", httpError(404, { exception: "OutputGemsViewsNotFound" }), undefined],
] as const)("reads GEMS views: %s", async (_case, response, expected) => {
  if (response instanceof AxiosError) {
    vi.mocked(client.get).mockRejectedValueOnce(response);
  } else {
    vi.mocked(client.get).mockResolvedValueOnce(response);
  }

  let thrown: Error | undefined;
  const result = await getGemsViews(output).catch((error: Error) => {
    thrown = error;
  });

  expect(thrown).toBe(expected === undefined ? response : undefined);
  expect(result).toEqual(expected);
});

test("returns no task ID when the views are already prepared", async () => {
  vi.mocked(client.post).mockRejectedValueOnce(httpError(417));

  await expect(materializeGemsViews(output)).resolves.toBeUndefined();
});

test.each([
  {
    mode: "year 2",
    mcYear: 2,
    matrix: { index, columns, data: [[0], [null]] },
  },
  {
    mode: "statistics",
    mcYear: undefined,
    matrix: {
      index: { ...index, startDate: null, steps: 1, stepSize: 1 },
      columns: [["H_PUMP", "MWh", "exp"]],
      data: [[3]],
    },
  },
  {
    mode: "an unsimulated year",
    mcYear: 3,
    matrix: { index: { ...index, startDate: null, steps: 0, stepSize: 1 }, columns: [], data: [] },
  },
])("reads the GEMS matrix for $mode", async ({ mcYear, matrix }) => {
  vi.mocked(client.get).mockResolvedValueOnce({ data: matrix });
  const { signal } = new AbortController();

  const result = await getGemsViewMatrix({ ...selection, mcYear }, signal);

  expect(client.get).toHaveBeenLastCalledWith(
    "/v1/studies/study-1/outputs/output-1/gems-views/storage%20%231/matrix",
    {
      params: { time_granularity: "hour", metric_location: "area3_node", mc_year: mcYear },
      signal,
    },
  );
  expect(result).toEqual(matrix);
});

test.each([
  { reason: "missing row", data: [[1]] },
  { reason: "extra value", data: [[1], [2, 3]] },
  { reason: "non-numeric value", data: [[1], ["2"]] },
  { reason: "multi-row undated index", index: { ...index, startDate: null }, data: [[1], [2]] },
])("rejects a malformed GEMS matrix with a $reason", async ({ data, index: rowIndex = index }) => {
  vi.mocked(client.get).mockResolvedValueOnce({ data: { index: rowIndex, columns, data } });

  await expect(getGemsViewMatrix(selection)).rejects.toThrow(ZodError);
});

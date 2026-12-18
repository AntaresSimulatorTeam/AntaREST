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

import type { GemsViewMatrixParams } from "@/services/api/studies/outputs/gemsViews/types";
import { createQueryClient } from "@/tests/queryUtils";
import { outputQueries } from "../queries";

vi.mock("@/services/api/client", () => ({ default: {} }));

test("cached GEMS results only apply to the same output and selection", () => {
  const client = createQueryClient();
  const selection: GemsViewMatrixParams = {
    studyId: "study",
    outputId: "output",
    viewId: "view_storage",
    timeGranularity: "hour",
    metricLocation: "area3_node",
    mcYear: 1,
  };

  client.setQueryData(outputQueries.gemsViewMatrix(selection).queryKey, {
    index: { startDate: null, steps: 0, timeGranularity: "hour", stepSize: 1 },
    columns: [],
    data: [],
  });

  for (const change of [
    { studyId: "another study" },
    { outputId: "another output" },
    { viewId: "view_thermal" },
    { timeGranularity: "day" },
    { metricLocation: "area2_node" },
    { mcYear: 2 },
    { mcYear: undefined },
  ] as const) {
    const { queryKey } = outputQueries.gemsViewMatrix({ ...selection, ...change });

    expect(client.getQueryData(queryKey)).toBeUndefined();
  }
});

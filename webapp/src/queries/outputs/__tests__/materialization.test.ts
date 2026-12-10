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

import { getGemsViews, materializeGemsViews } from "@/services/api/studies/outputs/gemsViews";
import type { GemsViewsState } from "@/services/api/studies/outputs/gemsViews/types";
import { createQueryClient, deferred } from "@/tests/queryUtils";
import { MutationObserver } from "@tanstack/react-query";
import { outputMutations } from "../mutations";
import { outputQueries } from "../queries";

vi.mock("@/services/api/client", () => ({ default: {} }));
vi.mock("@/services/api/studies/outputs/gemsViews");

test("a late preparation response preserves the completion refetch and ready metadata", async () => {
  const client = createQueryClient();
  const output = { studyId: "study", outputId: "output" };
  const metadata = outputQueries.gemsViews(output);
  const preparation = new MutationObserver(client, outputMutations.materializeGemsViews(output));
  const refresh = deferred<GemsViewsState>();
  const ready: GemsViewsState = { status: "READY", views: [] };
  client.setQueryData(metadata.queryKey, { status: "IN_PROGRESS", taskId: "task" });
  vi.mocked(getGemsViews).mockReturnValueOnce(refresh.promise);
  vi.mocked(materializeGemsViews).mockResolvedValue("task");

  const result = client.fetchQuery(metadata);
  await preparation.mutate();
  refresh.resolve(ready);
  await result;

  expect(client.getQueryData(metadata.queryKey)).toEqual(ready);

  await preparation.mutate();

  expect(client.getQueryData(metadata.queryKey)).toEqual(ready);
});

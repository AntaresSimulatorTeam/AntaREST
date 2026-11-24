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

import { defaultStringifySearch } from "@tanstack/react-router";
import { createOutputTestRouter } from "../../-shared/__tests__/createOutputTestRouter";

const selection = {
  category: "true",
  view: "1.0",
  location: "9007199254740993",
  aggregation: "null",
};

test.each([
  ["hand-built", `?${new URLSearchParams(selection)}`],
  ["copied", defaultStringifySearch(selection)],
])("preserves literal selection IDs in a %s output link", async (_source, search) => {
  const router = createOutputTestRouter(`/studies/study/explore/outputs/run${search}`, () => null);

  await router.load();

  expect(router.state.matches.at(-1)?.search).toMatchObject(selection);
});

test("reapplies output ID parsing on Back without changing search parsing on other routes", async () => {
  const outputs = "/studies/study/explore/outputs";
  const router = createOutputTestRouter(`${outputs}/run?location=1.0`, () => null);

  router.history.push(`${outputs}?location=1.0`);
  await router.load();

  expect(router.state.location.search).toMatchObject({ location: 1 });

  router.history.back();
  await router.load();

  expect(router.state.matches.at(-1)?.search).toMatchObject({ location: "1.0" });
});

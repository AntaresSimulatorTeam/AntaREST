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

import { createOutputTestRouter } from "../../-shared/__tests__/createOutputTestRouter";

test("a copied output link preserves selection IDs that look like JSON values", async () => {
  const selection = {
    category: "true",
    view: "1.0",
    location: "9007199254740993",
    aggregation: "null",
  };
  const router = createOutputTestRouter("/studies/study/explore/outputs", () => null);
  await router.load();

  await router.navigate({
    to: "/studies/$studyId/explore/outputs/$outputId",
    params: { studyId: "study", outputId: "run" },
    search: selection,
  });

  const reopened = createOutputTestRouter(router.history.location.href, () => null);
  await reopened.load();

  expect(reopened.state.matches.at(-1)?.search).toMatchObject(selection);
});

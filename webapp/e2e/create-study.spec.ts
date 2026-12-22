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

import { expect, test } from "./fixtures/test";

test("creates a managed study, lists it and opens it", async ({ page, api }) => {
  const name = `e2e-create-${Date.now()}`;

  // The dialog reads its default version once, at mount, so it must not open before versions load
  const versionsLoaded = page.waitForResponse("**/v1/studies/_versions");
  await page.goto("/studies");
  await versionsLoaded;
  await page.getByRole("button", { name: "Create", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("textbox", { name: "Study name" }).fill(name);
  await dialog.getByRole("button", { name: "Create" }).click();
  await expect(dialog).toBeHidden({ timeout: 30_000 });

  const study = await api.waitForStudyByName(name);
  try {
    expect(study).toMatchObject({ managed: true, workspace: "default" });

    // Creation does not navigate: the study shows up in the managed list
    await expect(page).toHaveURL(/\/studies$/);
    await page.getByText(name, { exact: true }).click();
    await expect(page).toHaveURL(`/studies/${study.id}`);
  } finally {
    await api.deleteStudy(study.id);
  }
});

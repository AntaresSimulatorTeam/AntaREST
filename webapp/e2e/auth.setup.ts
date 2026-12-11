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

import { expect, test as setup } from "@playwright/test";
import { E2E_ENV } from "./env";
import { ApiClient } from "./fixtures/api";
import { signIn } from "./fixtures/test";

setup("authenticate as admin and seed disk studies", async ({ page, request }) => {
  await page.goto("/studies");
  await expect(page).toHaveURL(/\/login/);
  await signIn(page);

  const gdpr = page.getByRole("dialog", { name: "GDPR Notice" });
  await gdpr.getByRole("button", { name: "Accept" }).click();
  await expect(gdpr).toBeHidden();
  await expect(page).toHaveURL(/\/studies$/);
  await expect(page.getByRole("button", { name: "Create", exact: true })).toBeVisible();

  await page.context().storageState({ path: E2E_ENV.authStatePath });

  const api = await ApiClient.authenticate(request, E2E_ENV.adminUsername, E2E_ENV.adminPassword);
  await api.scanWorkspace("studies");
  await api.waitForStudyByName("STA-mini");
});

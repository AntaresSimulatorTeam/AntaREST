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

import { expect, signIn, test } from "./fixtures/test";

test.use({ storageState: { cookies: [], origins: [] } });

test("login preserves the requested page after the GDPR notice is accepted", async ({ page }) => {
  await page.goto("/tasks");
  await expect(page).toHaveURL(/\/login\?redirect=/);

  await signIn(page);
  const gdpr = page.getByRole("dialog", { name: "GDPR Notice" });
  await gdpr.getByRole("button", { name: "Accept" }).click();

  await expect(gdpr).toBeHidden();
  await expect(page).toHaveURL(/\/tasks$/);
});

test("invalid credentials do not authenticate", async ({ page }) => {
  await page.goto("/login");
  await signIn(page, "wrong-password");

  await expect(page.getByRole("button", { name: "Sign In" })).toBeEnabled();
  await page.goto("/studies");
  await expect(page).toHaveURL(/\/login/);
});

test("rejecting the GDPR notice signs out", async ({ page }) => {
  await page.goto("/login");
  await signIn(page);
  await page
    .getByRole("dialog", { name: "GDPR Notice" })
    .getByRole("button", { name: "Sign Out" })
    .click();

  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("button", { name: "Sign In" })).toBeVisible();
});

test("sidebar sign out returns to the login page", async ({ page }) => {
  await page.goto("/login");
  await signIn(page);
  const gdpr = page.getByRole("dialog", { name: "GDPR Notice" });
  await gdpr.getByRole("button", { name: "Accept" }).click();
  await expect(gdpr).toBeHidden();

  await page.getByRole("button", { name: "Sign Out" }).click();
  await page
    .getByRole("dialog", { name: "Sign Out" })
    .getByRole("button", { name: "Confirm" })
    .click();

  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("button", { name: "Sign In" })).toBeVisible();
});

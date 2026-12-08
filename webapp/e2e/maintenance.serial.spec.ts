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

import type { Page } from "@playwright/test";
import { E2E_ENV } from "./env";
import { test as base, expect } from "./fixtures/test";

const test = base.extend<{ nonAdmin: Page }>({
  // A signed-in non-admin user, in its own browser context, on the studies page
  nonAdmin: async ({ browser, api }, use) => {
    const name = `e2e-nonadmin-${Date.now()}`;
    const password = "E2ePass123!";
    const user = await api.createUser(name, password);
    const context = await browser.newContext({
      baseURL: E2E_ENV.baseUrl,
      storageState: { cookies: [], origins: [] },
    });
    try {
      const page = await context.newPage();
      await page.goto("/studies");
      await page.getByLabel("NNI").fill(name);
      await page.getByLabel("Password").fill(password);
      await page.getByRole("button", { name: "Sign In" }).click();
      await page
        .getByRole("dialog", { name: "GDPR Notice" })
        .getByRole("button", { name: "Accept" })
        .click();
      await expect(page).toHaveURL(/\/studies$/);
      await use(page);
    } finally {
      await context.close();
      await api.deleteUser(user.id);
    }
  },
});

test.afterEach(async ({ api }) => {
  await api.setMaintenanceMode(false);
  await api.setMaintenanceMessage("");
});

test("broadcasts, persists and clears the information message", async ({ page, api, nonAdmin }) => {
  const message = `e2e maintenance message ${Date.now()}`;

  await page.goto("/settings/maintenance");
  const messageField = page.getByRole("textbox", { name: "Message" });
  await messageField.fill(message);
  await page.getByRole("button", { name: "Save" }).click();
  await expect.poll(() => api.getMaintenanceMessage()).toBe(message);

  // Only non-admin users get the popup
  const info = nonAdmin.getByRole("dialog", { name: "Information" });
  await expect(info).toContainText(message);
  await info.getByRole("button", { name: "Ok" }).click();
  await expect(info).toBeHidden();

  await page.reload();
  await expect(messageField).toHaveValue(message);

  await messageField.fill("");
  await page.getByRole("button", { name: "Save" }).click();
  await expect.poll(() => api.getMaintenanceMessage()).toBe("");
});

test("maintenance mode locks out non-admin users only", async ({ page, api, nonAdmin }) => {
  const lockout = nonAdmin.getByText("App under maintenance.");
  await expect(nonAdmin.getByRole("link", { name: "Studies" })).toBeVisible();

  await page.goto("/settings/maintenance");
  const maintenanceSwitch = page.getByRole("switch", { name: "Maintenance mode" });
  await maintenanceSwitch.check();
  await page.getByRole("button", { name: "Save" }).click();
  await expect.poll(() => api.getMaintenanceMode()).toBe(true);

  await expect(lockout).toBeVisible();
  await expect(nonAdmin.getByRole("link", { name: "Studies" })).toBeHidden();
  await page.goto("/studies");
  await expect(page.getByRole("button", { name: "Create", exact: true })).toBeVisible();

  await page.goto("/settings/maintenance");
  await maintenanceSwitch.uncheck();
  await page.getByRole("button", { name: "Save" }).click();
  await expect.poll(() => api.getMaintenanceMode()).toBe(false);
  await expect(lockout).toBeHidden();
});

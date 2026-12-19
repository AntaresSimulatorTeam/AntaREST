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
import { expect, test } from "./fixtures/test";

async function selectOption(page: Page, combobox: string, option: string) {
  await page.getByRole("combobox", { name: combobox }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
}

test("switches the UI language and back", async ({ page }) => {
  await page.goto("/settings/general");

  await selectOption(page, "Language", "French");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByRole("combobox", { name: "Langue" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Général" })).toBeVisible();

  await selectOption(page, "Langue", "Anglais");
  await page.getByRole("button", { name: "Sauvegarder" }).click();
  await expect(page.getByRole("combobox", { name: "Language" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "General" })).toBeVisible();
});

test("switches the theme mode", async ({ page }) => {
  await page.goto("/settings/general");
  const html = page.locator("html");

  // The app defaults to dark mode
  await selectOption(page, "Theme", "Light");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(html).toHaveClass(/\blight\b/);

  await selectOption(page, "Theme", "Dark");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(html).toHaveClass(/\bdark\b/);
});

test("shows the backend version and commit", async ({ page, request }) => {
  const res = await request.get(`${E2E_ENV.apiUrl}/version`);
  expect(res.ok()).toBe(true);
  const { version, gitcommit } = (await res.json()) as { version: string; gitcommit: string };

  await page.goto("/settings/about");
  await expect(page.getByRole("listitem").filter({ hasText: "Antares Web" })).toContainText(
    version,
  );
  await expect(page.getByRole("listitem").filter({ hasText: "Commit SHA" })).toContainText(
    gitcommit,
  );
});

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
import { expect, test } from "./fixtures/test";

async function openDiskWorkspace(page: Page) {
  await page.goto("/studies");
  await page.getByRole("treeitem", { name: "studies", exact: true }).click();
  await expect(page.getByText("STA-mini", { exact: true })).toBeVisible();
}

test("lists managed studies and disk studies", async ({ page, managedStudy }) => {
  await page.goto("/studies");
  await expect(page.getByText("Managed Studies")).toBeVisible();
  await expect(page.getByText(managedStudy.name, { exact: true })).toBeVisible();

  await expect(page.getByText("Disk Studies")).toBeVisible();
  await openDiskWorkspace(page);
  await expect(page.getByText("v7", { exact: true })).toBeVisible();
  await expect(page.getByText(managedStudy.name, { exact: true })).toBeHidden();
});

test("switches view mode and sort order", async ({ page }) => {
  await openDiskWorkspace(page);

  await page.getByRole("button", { name: "Grid view" }).click();
  await expect(page.getByRole("button", { name: "Grid view" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  await expect(page.getByText("STA-mini", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "List view" }).click();
  await expect(page.getByRole("button", { name: "List view" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );

  const sort = page.getByRole("combobox", { name: "View by" });
  await sort.click();
  await page.getByRole("option", { name: "Date" }).first().click();
  await expect(sort).toHaveText("Date");
  await expect(page.getByText("STA-mini", { exact: true })).toBeVisible();
});

test("searches and resets filters", async ({ page, managedStudy }) => {
  await page.goto("/studies");
  await expect(page.getByText(managedStudy.name, { exact: true })).toBeVisible();

  const search = page.getByPlaceholder("Search");
  await search.fill("no-study-matches-this");
  await search.press("Enter");
  await expect(page.getByText(managedStudy.name, { exact: true })).toBeHidden();
  await search.fill("");
  await expect(page.getByText(managedStudy.name, { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Filters", exact: true }).click();
  const drawer = page.getByRole("presentation").filter({ has: page.getByText("Reset") });
  await drawer.getByRole("button", { name: "Reset" }).click();
  await expect(drawer).toBeHidden();
});

test("opens the scan dialog in a disk workspace", async ({ page }) => {
  await openDiskWorkspace(page);
  await page.getByRole("button", { name: "Scan folder" }).click();

  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/Scan folder/)).toBeVisible();
  await expect(dialog.getByLabel("Recursive scan")).toBeVisible();
});

test("opens a disk study page", async ({ page }) => {
  await openDiskWorkspace(page);
  await page.getByText("STA-mini", { exact: true }).click();

  await expect(page).toHaveURL(/\/studies\/[0-9a-f-]{36}$/);
  await expect(page.getByText(/TYNDP 2018/)).toBeVisible();
  await expect(page.getByText("Areas", { exact: true })).toBeVisible();
  await expect(page.getByText("4", { exact: true })).toBeVisible();
  await expect(page.getByText("Links", { exact: true })).toBeVisible();
  await expect(page.getByText("3", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Explore" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy to database" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Launch" })).toBeVisible();
});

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

async function confirm(page: Page) {
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
}

// STA-mini's legacy Xpansion `settings.ini` makes the backend answer 422: use a fresh study
test("initializes Xpansion, manages candidates, settings and resources, then deletes it", async ({
  page,
  api,
  managedStudyWithAreas: { id, areaA, areaB },
}) => {
  const candidate = "e2e_candidate";
  const link = `${areaA.id} - ${areaB.id}`;
  const constraintFile = { name: "e2e-constraints.txt", content: "e2e_constraint: 1 <= 2\n" };

  await page.goto(`/studies/${id}/explore/xpansion`);
  await page.getByRole("button", { name: "New Xpansion configuration" }).click();
  // Wait for each UI change to settle before reading the files the backend may still be writing
  await expect(page.getByRole("tab", { name: "Candidates" })).toBeVisible();
  expect(await api.xpansionExists(id)).toBe(true);

  // Candidates
  await page.getByRole("button", { name: "Add", exact: true }).click();
  const creation = page.getByRole("dialog", { name: "New candidate" });
  await creation.getByRole("textbox", { name: "Name" }).fill(candidate);
  await creation.getByRole("combobox", { name: /^Link/ }).click();
  await page.getByRole("option", { name: link }).click();
  await creation.getByRole("spinbutton", { name: "Annual cost (€/MW)" }).fill("100");
  await creation.getByRole("button", { name: "Save" }).click();
  await expect(creation).toBeHidden();
  expect(await api.listXpansionCandidates(id)).toEqual([
    expect.objectContaining({ name: candidate, link }),
  ]);

  await expect(page.getByRole("textbox", { name: "Name" })).toHaveValue(candidate);
  await page
    .getByRole("button", { name: "Save", exact: true })
    .locator("..")
    .getByRole("button", { name: "Delete" })
    .click();
  await confirm(page);
  await expect(page.getByText("No Xpansion candidates")).toBeVisible();
  expect(await api.listXpansionCandidates(id)).toEqual([]);

  // Settings
  await page.getByRole("tab", { name: "Settings" }).click();
  await page.getByRole("spinbutton", { name: "Max Iterations Count" }).fill("42");
  const saved = page.waitForResponse(
    (res) => res.request().method() === "PUT" && res.url().endsWith("/xpansion/settings"),
  );
  await page.getByRole("button", { name: "Save", exact: true }).click();
  expect((await saved).ok()).toBe(true);
  expect(await api.getXpansionSettings(id)).toMatchObject({ max_iteration: 42 });

  // Resources
  await page.getByRole("tab", { name: "Constraints" }).click();
  await page.getByRole("button", { name: "Import", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Import" })
    .locator('input[type="file"]')
    .setInputFiles({
      name: constraintFile.name,
      mimeType: "text/plain",
      buffer: Buffer.from(constraintFile.content),
    });
  const row = page.getByRole("row").filter({ hasText: constraintFile.name });
  await expect(row).toBeVisible();
  expect(Object.keys(await api.getRaw<object>(id, "user/expansion/constraints"))).toEqual([
    constraintFile.name,
  ]);

  await row.getByRole("button", { name: "View" }).click();
  const preview = page.getByRole("dialog", { name: constraintFile.name });
  await expect(preview).toContainText(constraintFile.content.trim());
  await preview.getByRole("button", { name: "Close" }).click();
  await expect(preview).toBeHidden();

  await row.getByRole("button", { name: "Delete" }).click();
  await confirm(page);
  await expect(row).toBeHidden();
  expect(Object.keys(await api.getRaw<object>(id, "user/expansion/constraints"))).toEqual([]);

  // Configuration deletion
  await page.getByRole("tab", { name: "Candidates" }).click();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await confirm(page);
  await expect(page.getByRole("button", { name: "New Xpansion configuration" })).toBeVisible();
  expect(await api.xpansionExists(id)).toBe(false);
});

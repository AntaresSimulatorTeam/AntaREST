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
import type { Asset } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

// Creates an asset from the grouped table of the current page, then deletes it
async function createAndDeleteAsset(
  page: Page,
  { name, group, list }: { name: string; group: string; list: () => Promise<Asset[]> },
) {
  await page.getByRole("button", { name: "Add", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Add" });
  await dialog.getByRole("textbox", { name: "Name" }).fill(name);
  await dialog.getByRole("combobox", { name: "Group" }).fill(group);
  // Close the Autocomplete popper, which covers the Save button
  await page.keyboard.press("Escape");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();

  const row = page.getByRole("row").filter({ hasText: name });
  await expect(row).toBeVisible();
  await expect.poll(list).toEqual([expect.objectContaining({ name })]);

  // Clicking a row outside its name link selects it
  await row.click({ position: { x: 5, y: 5 } });
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect(row).toBeHidden();
  await expect.poll(list).toEqual([]);
}

test("creates and deletes a thermal cluster", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  await page.goto(`/studies/${studyId}/explore/modeling/areas/${areaA.id}/thermals`);

  await createAndDeleteAsset(page, {
    name: "Nuclear 1",
    group: "Nuclear",
    list: () => api.listThermalClusters(studyId, areaA.id),
  });
});

test("creates and deletes a short-term storage", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  await page.goto(`/studies/${studyId}/explore/modeling/areas/${areaA.id}/storages`);

  await createAndDeleteAsset(page, {
    name: "Battery 1",
    group: "Battery",
    list: () => api.listStorages(studyId, areaA.id),
  });
});

test("creates and deletes a renewable cluster", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  await api.updateAdvancedParameters(studyId, { renewableGenerationModelling: "clusters" });
  await page.goto(`/studies/${studyId}/explore/modeling/areas/${areaA.id}/renewables`);

  await createAndDeleteAsset(page, {
    name: "Solar PV 1",
    group: "Solar PV",
    list: () => api.listRenewableClusters(studyId, areaA.id),
  });
});

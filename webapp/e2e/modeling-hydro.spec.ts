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
import { waitForMatrixGrid } from "./fixtures/matrix";
import { expect, test } from "./fixtures/test";

async function openHydroTab(page: Page, studyId: string, areaId: string, tab: string) {
  await page.goto(`/studies/${studyId}/explore/modeling/areas/${areaId}/hydro/${tab}`);
  // The first load can be slow while parallel tests load the backend
  await expect(page.getByRole("tab", { name: "Management options" })).toBeVisible({
    timeout: 15_000,
  });
}

async function selectTab(page: Page, name: string) {
  const tab = page.getByRole("tab", { name, exact: true });
  await tab.click();
  await expect(tab).toHaveAttribute("aria-selected", "true");
}

test("edits the hydro management options and inflow structure", async ({
  page,
  api,
  managedStudyWithAreas,
}) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  await openHydroTab(page, studyId, areaA.id, "management-options");

  await page.getByRole("switch", { name: "Reservoir management", exact: true }).check();
  await page.getByRole("spinbutton", { name: "Reservoir capacity (MWh)" }).fill("5000");
  await page.getByRole("switch", { name: "Follow load modulations" }).uncheck();
  const save = page.getByRole("button", { name: "Save" });
  await save.click();
  await expect(save).toBeDisabled();
  await expect
    .poll(() => api.getHydroForm(studyId, areaA.id))
    .toMatchObject({
      reservoir: true,
      reservoirCapacity: 5000,
      followLoad: false,
    });

  // The page also holds two matrices with their own "Save" buttons: scope to the form,
  // whose icon-only submit button has no accessible name
  await selectTab(page, "Inflow structure");
  const correlation = page.getByRole("spinbutton", { name: "Inter-Monthly Correlation" });
  const inflowForm = page.locator("form").filter({ has: correlation });
  await correlation.fill("0.8");
  await inflowForm.locator('button[type="submit"]').click();
  await expect(inflowForm.locator('button[type="submit"]')).toBeDisabled();
  await expect
    .poll(() => api.getHydroInflowStructure(studyId, areaA.id))
    .toEqual({ interMonthlyCorrelation: 0.8 });
  await expect(page.getByRole("button", { name: "Save" })).toHaveCount(2);
});

test("edits the hydro allocation and correlation", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA, areaB } = managedStudyWithAreas;
  await openHydroTab(page, studyId, areaA.id, "allocation");

  // Allocation coefficients have no accessible name: rows follow the areas order
  await page.getByRole("combobox", { name: "Add an area" }).click();
  await page.getByRole("option", { name: "Area B" }).click();
  const allocation = page.locator("form").getByRole("spinbutton");
  await expect(allocation).toHaveCount(2);
  await allocation.nth(1).fill("0.5");
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(async () => (await api.getHydroAllocation(studyId, areaA.id)).allocation)
    .toEqual([
      { areaId: areaA.id, coefficient: 1 },
      { areaId: areaB.id, coefficient: 0.5 },
    ]);

  await selectTab(page, "Correlation");
  await page.getByRole("combobox", { name: "Add an area" }).click();
  await page.getByRole("option", { name: "Area B" }).click();
  const coefficients = page.getByRole("spinbutton", { name: "Coeff. (%)" });
  await expect(coefficients).toHaveCount(2);
  // The area's own correlation is fixed at 100%
  await expect(coefficients.first()).toBeDisabled();
  await coefficients.nth(1).fill("40");
  await page.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(async () => (await api.getHydroCorrelation(studyId, areaA.id)).correlation)
    .toEqual([
      { areaId: areaA.id, coefficient: 100 },
      { areaId: areaB.id, coefficient: 40 },
    ]);
});

test("shows the hydro matrices", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  const limitTabs = [
    "Max Hourly Gen Power",
    "Max Hourly Pump Power",
    "Max Daily Gen Energy",
    "Max Daily Pump Energy",
  ];
  await openHydroTab(page, studyId, areaA.id, "reservoir-levels");

  for (const tab of [
    "Reservoir levels",
    "Water values",
    "Hydro Storage",
    "Run of river",
    "Min Gen",
  ]) {
    await selectTab(page, tab);
    await waitForMatrixGrid(page);
  }
  // Hourly and daily limits require `hydroPmax: "hourly"` (v9.2+)
  await expect(page.getByRole("tab", { name: limitTabs[0] })).toBeHidden();

  await api.updateCompatibilityParameters(studyId, { hydroPmax: "hourly" });
  await openHydroTab(page, studyId, areaA.id, "management-options");
  for (const tab of limitTabs) {
    await selectTab(page, tab);
    await waitForMatrixGrid(page);
  }
});

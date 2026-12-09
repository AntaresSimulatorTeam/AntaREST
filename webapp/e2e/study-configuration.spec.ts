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

import type { Locator, Page } from "@playwright/test";
import { waitForMatrixGrid } from "./fixtures/matrix";
import { expect, test } from "./fixtures/test";

async function openConfigTab(page: Page, studyId: string, path: string) {
  await page.goto(`/studies/${studyId}/explore/configuration/${path}`);
}

// A `SelectFE` combobox is named after its label followed by its current value
async function selectOption(page: Page, label: string, option: string) {
  await page.getByRole("combobox", { name: new RegExp(`^${label}`) }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
}

// Waits for the save request: reading the config while the backend writes it can fail
async function save(page: Page, container: Page | Locator = page) {
  const saved = page.waitForResponse((res) => res.request().method() === "PUT");
  await container.getByRole("button", { name: "Save", exact: true }).click();
  expect((await saved).ok()).toBe(true);
}

test("edits the general parameters and opens their dialogs", async ({
  page,
  api,
  managedStudyWithAreas: { id },
}) => {
  await openConfigTab(page, id, "general");
  // The form renders once its values load
  await expect(page.getByRole("spinbutton", { name: "Number" })).toHaveValue("1", {
    timeout: 15_000,
  });

  // shortcut: `nbYears` stays at 1 because the backend can apply the playlist update on a stale
  // cached config (500 `KeyError` on new MC years), edit it once that race is fixed
  await selectOption(page, "Mode", "Adequacy");
  await page.getByRole("textbox", { name: "Horizon" }).fill("2030-2031");
  await selectOption(page, "Building mode", "Custom");
  await selectOption(page, "Selection mode", "Custom");
  await selectOption(page, "Thematic trimming", "Custom");
  await save(page);
  expect(await api.getConfigForm(id, "general")).toMatchObject({
    mode: "Adequacy",
    horizon: "2030-2031",
    buildingMode: "Custom",
    selectionMode: true,
    thematicTrimming: true,
  });

  // Each "Settings" button opens the dialog of the field it follows
  const settings = page.getByRole("button", { name: "Settings", exact: true });

  await settings.nth(0).click();
  const builder = page.getByRole("dialog", { name: "MC Scenario builder" });
  await expect(builder.getByRole("tab", { name: "Load" })).toBeVisible();
  await builder.getByRole("button", { name: "Close" }).click();
  await expect(builder).toBeHidden();

  await settings.nth(1).click();
  const playlist = page.getByRole("dialog", { name: "MC Scenario playlist" });
  await playlist.getByRole("button", { name: "Disable", exact: true }).click();
  await save(page, playlist);
  expect(await api.getConfigForm(id, "playlist")).toEqual({ 1: { status: false, weight: 1 } });
  await playlist.getByRole("button", { name: "Close" }).click();
  await expect(playlist).toBeHidden();

  await settings.nth(2).click();
  const trimming = page.getByRole("dialog", { name: "Thematic Trimming" });
  // The actions only affect fields once the current config is loaded
  await expect(trimming.getByRole("switch").first()).toBeChecked();
  await trimming.getByRole("button", { name: "Disable all" }).first().click();
  await expect(trimming.getByRole("switch", { checked: true })).toHaveCount(0);
  await save(page, trimming);
  expect(Object.values(await api.getConfigForm(id, "thematictrimming"))).not.toContain(true);
  await trimming.getByRole("button", { name: "Cancel" }).click();
  await expect(trimming).toBeHidden();
});

test("edits the optimization, advanced, compatibility and adequacy patch parameters", async ({
  page,
  api,
  managedStudyWithAreas: { id },
}) => {
  await openConfigTab(page, id, "optimization");
  await selectOption(page, "Simplex optimization range", "day");
  await page.getByRole("switch", { name: "Hurdle costs" }).uncheck();
  await save(page);
  expect(await api.getConfigForm(id, "optimization")).toMatchObject({
    simplexOptimizationRange: "day",
    hurdleCosts: false,
  });

  await openConfigTab(page, id, "advanced-params");
  await page.getByRole("spinbutton", { name: "Wind time-series generation" }).fill("1234");
  await selectOption(page, "Unit commitment mode", "accurate");
  await save(page);
  expect(await api.getConfigForm(id, "advancedparameters")).toMatchObject({
    seedTsgenWind: 1234,
    unitCommitmentMode: "accurate",
  });

  await openConfigTab(page, id, "compatibility");
  await selectOption(page, "Hydro Pmax", "Hourly");
  await save(page);
  expect(await api.getConfigForm(id, "compatibility")).toMatchObject({ hydroPmax: "hourly" });

  await openConfigTab(page, id, "adequacy-patch/general");
  await page.getByRole("switch", { name: "Enable adequacy patch" }).check();
  await save(page);
  expect(await api.getConfigForm(id, "adequacypatch")).toMatchObject({ enableAdequacyPatch: true });
});

test("triggers the thermal time-series generation", async ({
  page,
  api,
  managedStudyWithAreas: { id },
}) => {
  await openConfigTab(page, id, "ts-generation");
  const generation = page.waitForResponse(
    (res) => res.url().includes(`/v1/studies/${id}/timeseries/generate`) && res.ok(),
  );
  await page.getByRole("button", { name: "Generate TS" }).click();
  const taskId = (await (await generation).json()) as string;

  await expect
    .poll(async () => (await api.listTasks()).find((task) => task.id === taskId)?.status, {
      timeout: 30_000,
    })
    .toBe(3);
});

test("renders the economic options and geographic trimming grids", async ({
  page,
  managedStudyWithAreas: { id },
}) => {
  await openConfigTab(page, id, "eco-options");
  await expect(await waitForMatrixGrid(page)).toContainText("area a");

  await openConfigTab(page, id, "geo-trimming/areas");
  await expect(await waitForMatrixGrid(page)).toContainText("area b");
});

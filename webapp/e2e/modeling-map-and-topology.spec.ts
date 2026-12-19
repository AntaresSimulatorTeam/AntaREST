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
import { expect, test } from "./fixtures/test";

async function openMap(page: Page, studyId: string) {
  await page.goto(`/studies/${studyId}/explore/modeling/map`);
  // The first load can be slow while parallel tests load the backend
  await expect(page.getByRole("button", { name: "Settings" })).toBeVisible({ timeout: 15_000 });
}

// Area nodes are SVG buttons inside the map graph
const mapNode = (page: Page, name: string | RegExp) =>
  page.getByRole("img").getByRole("button", { name, exact: true });

// Glide Data Grid mirrors canvas cells in an accessibility table: toggle a boolean cell with Space
async function toggleGridCell(grid: Locator, row: number, col: number) {
  const cell = grid.locator(`td[role="gridcell"][aria-colindex="${col + 2}"]`).nth(row);
  await cell.focus();
  await expect(cell).toHaveAttribute("aria-selected", "true");
  await cell.press("Space");
}

test("creates, recolors and deletes an area", async ({ page, api, managedStudy }) => {
  await openMap(page, managedStudy.id);

  await page.getByRole("button", { name: "Add", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "New Area" });
  await dialog.getByRole("textbox", { name: "Name" }).fill("North Area");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
  // The map labels a new area with its ID until the page reloads
  const areaName = /^north area$/i;
  await expect(mapNode(page, areaName)).toBeVisible();
  await expect
    .poll(() => api.listAreas(managedStudy.id))
    .toEqual([expect.objectContaining({ id: "north area", name: "North Area" })]);

  await page.getByRole("searchbox", { name: "Search" }).fill("north");
  await page.getByRole("button", { name: areaName }).first().click();
  await expect(page.getByRole("textbox", { name: "Area name" })).toHaveValue(areaName);

  const hex = page.getByRole("textbox", { name: "hex" });
  await hex.fill("#1E90FF");
  await hex.press("Tab");
  await expect
    .poll(async () => (await api.listAreasUi(managedStudy.id))["north area"].ui)
    .toMatchObject({ color_r: 30, color_g: 144, color_b: 255 });

  await page.getByRole("button", { name: "Delete" }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect(mapNode(page, areaName)).toBeHidden();
  await expect.poll(() => api.listAreas(managedStudy.id)).toEqual([]);
});

test("shows and deletes the links of a selected area", async ({
  page,
  api,
  managedStudyWithAreas,
}) => {
  const { id: studyId } = managedStudyWithAreas;
  await openMap(page, studyId);
  await expect(page.getByText("1 Links")).toBeVisible();

  await page.getByRole("button", { name: "Area A", exact: true }).first().click();
  await expect(page.getByRole("textbox", { name: "Area name" })).toHaveValue("Area A");
  await page.getByText("Area A / Area B", { exact: true }).click();
  await expect(page.getByText("Area 1")).toBeVisible();
  await expect(page.getByText("area a", { exact: true })).toBeVisible();
  await expect(page.getByText("area b", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Delete" }).click();
  const confirmation = page.getByRole("dialog", { name: "Confirmation" });
  await expect(confirmation).toContainText("area a%area b");
  await confirmation.getByRole("button", { name: "Confirm" }).click();
  await expect(page.getByText("0 Links")).toBeVisible();
  await expect.poll(() => api.listLinks(studyId)).toEqual([]);
});

test("zooms the map", async ({ page, managedStudyWithAreas }) => {
  await openMap(page, managedStudyWithAreas.id);
  const node = mapNode(page, "Area A");
  const zoomIn = page.getByRole("button", { name: "Zoom in" });
  const zoomOut = page.getByRole("button", { name: "Zoom out" });
  const nodeWidth = async () => (await node.boundingBox())?.width ?? 0;

  const initialWidth = await nodeWidth();
  await zoomIn.click();
  await expect.poll(nodeWidth).toBeGreaterThan(initialWidth);

  // The minimum zoom level is reached in a few steps from the initial one
  await expect(async () => {
    await zoomOut.click();
    await expect(zoomOut).toBeDisabled({ timeout: 500 });
  }).toPass();
  expect(await nodeWidth()).toBeLessThan(initialWidth);
  await expect(zoomIn).toBeEnabled();
});

test("manages layers and districts in the map settings", async ({
  page,
  api,
  managedStudyWithAreas,
}) => {
  const { id: studyId } = managedStudyWithAreas;
  const layerName = "North layer";
  const districtName = "North district";
  await openMap(page, studyId);

  await page.getByRole("button", { name: "Settings" }).click();
  await expect(page.getByRole("tab", { name: "Layers" })).toHaveAttribute("aria-selected", "true");

  // Layers: create, assign "Area A" through the boolean grid, then filter the map with its chip
  await page.getByRole("button", { name: "Add layer" }).click();
  const layerDialog = page.getByRole("dialog", { name: "Add layer" });
  await layerDialog.getByRole("textbox", { name: "Name" }).fill(layerName);
  await layerDialog.getByRole("button", { name: "Save" }).click();
  await expect(layerDialog).toBeHidden();
  await expect
    .poll(async () => (await api.listLayers(studyId)).find((l) => l.name === layerName))
    .toMatchObject({ areas: [] });

  const layersPanel = page.getByRole("tabpanel");
  await toggleGridCell(layersPanel, 0, 0);
  await layersPanel.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(async () => (await api.listLayers(studyId)).find((l) => l.name === layerName))
    .toMatchObject({ areas: ["area a"] });

  // Districts: create and assign "Area B"
  await page.getByRole("tab", { name: "Districts" }).click();
  await page.getByRole("button", { name: "Add district" }).click();
  const districtDialog = page.getByRole("dialog", { name: "Add district" });
  await districtDialog.getByRole("textbox", { name: "Name" }).fill(districtName);
  await districtDialog.getByRole("textbox", { name: "Comments" }).fill("e2e comments");
  await districtDialog.getByRole("button", { name: "Save" }).click();
  await expect(districtDialog).toBeHidden();
  await expect
    .poll(async () => (await api.listDistricts(studyId)).find((d) => d.name === districtName))
    .toMatchObject({ areas: [], comments: "e2e comments" });

  const districtsPanel = page.getByRole("tabpanel");
  // Column 0 is the default "All areas" district
  await toggleGridCell(districtsPanel, 1, 1);
  await districtsPanel.getByRole("button", { name: "Save" }).click();
  await expect
    .poll(async () => (await api.listDistricts(studyId)).find((d) => d.name === districtName))
    .toMatchObject({ areas: ["area b"] });

  await page.getByRole("button", { name: "Back" }).click();
  await page.getByRole("button", { name: layerName }).click();
  await expect(mapNode(page, "Area A")).toBeVisible();
  await expect(mapNode(page, "Area B")).toBeHidden();
  await page.getByRole("button", { name: "All", exact: true }).click();
  await expect(mapNode(page, "Area B")).toBeVisible();

  // Delete the layer and the district through their edit dialogs
  await page.getByRole("button", { name: "Settings" }).click();
  await page.getByRole("button", { name: "Edit layers" }).click();
  const editLayer = page.getByRole("dialog", { name: "Edit layers" });
  await editLayer.getByRole("combobox", { name: "Layers" }).click();
  await page.getByRole("option", { name: layerName }).click();
  await editLayer.getByRole("button", { name: "Delete" }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect
    .poll(async () => (await api.listLayers(studyId)).map((l) => l.name))
    .toEqual(["All"]);

  await page.getByRole("tab", { name: "Districts" }).click();
  await page.getByRole("button", { name: "Edit districts" }).click();
  const editDistrict = page.getByRole("dialog", { name: "Edit districts" });
  await editDistrict.getByRole("combobox", { name: "Districts" }).click();
  await page.getByRole("option", { name: districtName }).click();
  await editDistrict.getByRole("button", { name: "Delete" }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect
    .poll(async () => (await api.listDistricts(studyId)).map((d) => d.name))
    .toEqual(["All areas"]);
});

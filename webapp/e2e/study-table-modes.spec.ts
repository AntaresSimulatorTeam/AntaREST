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

import type { Locator } from "@playwright/test";
import type { ApiClient } from "./fixtures/api";
import { waitForMatrixGrid } from "./fixtures/matrix";
import { expect, test } from "./fixtures/test";

// Table modes are stored per user across all studies: delete every template a test created
async function deleteTableModes(api: ApiClient, name: string) {
  for (const tableMode of await api.listTableModes()) {
    if (tableMode.table_name === name) {
      await api.deleteTableMode(tableMode.table_id);
    }
  }
}

// `ListFE` pairs an unlabeled autocomplete with an "Add" button
async function addColumn(dialog: Locator, column: string) {
  await dialog.getByRole("combobox").last().fill(column);
  await dialog.page().getByRole("option", { name: column, exact: true }).click();
  await dialog.getByRole("button", { name: "Add", exact: true }).click();
}

test("creates, views, edits and deletes a table template", async ({
  page,
  api,
  managedStudyWithAreas: { id },
}) => {
  const name = `e2e-table-${Date.now()}`;

  try {
    await page.goto(`/studies/${id}/explore/table-modes`);
    await page.getByRole("button", { name: "Add", exact: true }).click();
    const creation = page.getByRole("dialog", { name: "Add table" });
    await creation.getByRole("textbox", { name: "Name" }).fill(name);
    await addColumn(creation, "Energy Cost Unsupplied");
    await creation.getByRole("button", { name: "Save" }).click();
    await expect(creation).toBeHidden();
    await expect(page.getByRole("link", { name })).toBeVisible();

    await expect
      .poll(async () => (await api.listTableModes()).find((t) => t.table_name === name))
      .toMatchObject({ table_type: "areas", table_columns: ["energyCostUnsupplied"] });
    const grid = await waitForMatrixGrid(page);
    await expect(grid).toContainText("area a");
    await expect(grid).toContainText("Energy Cost Unsupplied");

    await page.getByRole("button", { name: "Edit", exact: true }).click();
    const edition = page.getByRole("dialog", { name: "Edit table" });
    await addColumn(edition, "Energy Cost Spilled");
    await edition.getByRole("button", { name: "Save" }).click();
    await expect(edition).toBeHidden();
    await expect
      .poll(async () => (await api.listTableModes()).find((t) => t.table_name === name))
      .toMatchObject({ table_columns: ["energyCostUnsupplied", "energyCostSpilled"] });
    await expect(grid).toContainText("Energy Cost Spilled");

    await page.getByRole("button", { name: "Delete", exact: true }).click();
    await page
      .getByRole("dialog", { name: "Confirmation" })
      .getByRole("button", { name: "Confirm" })
      .click();
    await expect(page.getByRole("link", { name })).toBeHidden();
    await expect
      .poll(async () => (await api.listTableModes()).map((t) => t.table_name))
      .not.toContain(name);
  } finally {
    await deleteTableModes(api, name);
  }
});

test("migrates the legacy browser templates to the backend", async ({
  page,
  api,
  managedStudyWithAreas: { id },
}) => {
  const name = `e2e-legacy-table-${Date.now()}`;

  try {
    await page.goto(`/studies/${id}`);
    await expect(page.getByRole("link", { name: "Explore" })).toBeVisible({ timeout: 15_000 });
    const legacyKey = await page.evaluate(
      (template) => {
        const { id: userId } = JSON.parse(localStorage.getItem("antares-web.authUser") ?? "{}");
        const key = `antares-web.${userId}.studies.model.tableMode.templates`;
        localStorage.setItem(key, JSON.stringify([template]));
        return key;
      },
      { name, type: "areas", columns: ["filterSynthesis"] },
    );

    await page.goto(`/studies/${id}/explore/table-modes`);
    await expect(page.getByText("1 table migrated successfully")).toBeVisible();
    // The migration panel sits in an `aria-hidden` MUI `Backdrop`, out of the accessibility tree
    await page.getByText("Close", { exact: true }).filter({ visible: true }).click();
    await expect(page.getByText("1 table migrated successfully")).toBeHidden();
    await expect(page.getByRole("link", { name })).toBeVisible();

    expect(await page.evaluate((key) => localStorage.getItem(key), legacyKey)).toBeNull();
    expect((await api.listTableModes()).filter((t) => t.table_name === name)).toEqual([
      expect.objectContaining({ table_type: "areas", table_columns: ["filterSynthesis"] }),
    ]);
  } finally {
    await deleteTableModes(api, name);
  }
});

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

import { expect, test } from "./fixtures/test";

test("creates, searches, previews, renames and deletes a matrix dataset", async ({ page, api }) => {
  const name = `e2e-dataset-${Date.now()}`;
  const newName = `${name}-renamed`;

  await page.goto("/data");
  await page.getByRole("button", { name: "Add", exact: true }).click();
  const creation = page.getByRole("dialog", { name: "Create new matrix dataset" });
  await creation.getByRole("textbox", { name: "Dataset name" }).fill(name);
  await creation.locator('input[type="file"]').setInputFiles({
    name: "matrix.tsv",
    mimeType: "text/tab-separated-values",
    buffer: Buffer.from("1\t2\n3\t4\n"),
  });
  await creation.getByRole("button", { name: "Save" }).click();
  await expect(creation).toBeHidden();

  const [dataset] = await api.searchDatasets(name);
  try {
    expect(dataset).toMatchObject({ name, matrices: [{ name: "matrix.tsv" }] });

    const listItem = page.getByText(name, { exact: true });
    await expect(listItem).toBeVisible();
    const search = page.getByPlaceholder("Search");
    await search.fill("no-dataset-matches-this");
    await expect(listItem).toBeHidden();
    await search.fill(name);
    await expect(listItem).toBeVisible();
    await search.fill("");
    await expect(listItem).toBeVisible();

    await listItem.click();
    await expect(page.getByText(`Matrices - ${name}`)).toBeVisible();
    const matrixRow = page.getByRole("row").filter({ hasText: "matrix.tsv" });
    await matrixRow.getByRole("button", { name: "View" }).click();
    const preview = page.getByRole("dialog", { name: "From database" });
    await expect(preview).toBeVisible();
    await preview.getByRole("button", { name: "Close" }).click();
    await expect(preview).toBeHidden();

    await page.getByRole("button", { name: "Edit" }).click();
    const edition = page.getByRole("dialog", { name });
    const nameField = edition.getByRole("textbox", { name: "Dataset name" });
    // The dialog fills the name only once groups load, overwriting anything typed before
    await expect(nameField).toHaveValue(name);
    await nameField.fill(newName);
    await edition.getByRole("button", { name: "Save" }).click();
    await expect(edition).toBeHidden();
    await expect(page.getByText(`Matrices - ${newName}`)).toBeVisible();
    await expect.poll(async () => (await api.searchDatasets(newName))[0]?.id).toBe(dataset.id);

    await page.getByRole("button", { name: "Delete" }).click();
    await page
      .getByRole("dialog", { name: "Confirmation" })
      .getByRole("button", { name: "Confirm" })
      .click();
    await expect(page.getByText(newName, { exact: true })).toBeHidden();
    await expect.poll(() => api.searchDatasets(name)).toEqual([]);
  } finally {
    // The name search matches substrings, so it also finds the renamed dataset
    for (const { id } of await api.searchDatasets(name)) {
      await api.deleteDataset(id);
    }
  }
});

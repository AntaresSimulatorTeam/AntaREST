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

async function deleteItem(page: Page, name: string, confirmTitle: string) {
  await page
    .getByRole("listitem")
    .filter({ hasText: name })
    .getByRole("button", { name: "Actions" })
    .click();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  // The list reloads while deleting: wait for the request, not for the link to disappear
  const deleted = page.waitForResponse((res) => res.request().method() === "DELETE");
  await page
    .getByRole("dialog", { name: confirmTitle })
    .getByRole("button", { name: "Delete" })
    .click();
  expect((await deleted).ok()).toBe(true);
  await expect(page.getByRole("link", { name })).toBeHidden();
}

test("browses the raw study tree and edits the user folder", async ({
  page,
  api,
  managedStudy: { id },
}) => {
  const folder = "e2e-folder";
  const file = { name: "e2e-file.txt", content: "e2e debug content" };
  const userEntries = async () => Object.keys(await api.getRaw<object>(id, "user", 2));

  await page.goto(`/studies/${id}/explore/debug`);
  const tree = page.getByRole("tree");
  await expect(tree.getByText("settings", { exact: true })).toBeVisible({ timeout: 15_000 });
  // Click the label: an expanded tree item's center lands on its children
  await tree.getByText("user", { exact: true }).click();
  await expect(page).toHaveURL(/[?&]path=user$/);

  await page.getByRole("button", { name: "New Folder" }).click();
  const creation = page.getByRole("dialog", { name: "New Folder" });
  await creation.getByRole("textbox", { name: "Folder" }).fill(folder);
  await creation.getByRole("button", { name: "Create" }).click();
  await expect(creation).toBeHidden();
  await expect(page.getByRole("link", { name: folder })).toBeVisible();

  // react-dropzone opens the File System Access picker, which Playwright cannot drive
  await page.locator('input[type="file"]').setInputFiles({
    name: file.name,
    mimeType: "text/plain",
    buffer: Buffer.from(file.content),
  });
  await expect(page.getByRole("link", { name: file.name })).toBeVisible();
  expect(await userEntries()).toEqual(expect.arrayContaining([folder, file.name]));

  await page.getByRole("link", { name: file.name }).click();
  await expect(page.getByText(file.content)).toBeVisible();
  await tree.getByText("user", { exact: true }).click();

  await deleteItem(page, file.name, "Delete file?");
  await deleteItem(page, folder, "Delete folder?");
  const remaining = await userEntries();
  expect(remaining).not.toContain(folder);
  expect(remaining).not.toContain(file.name);
});

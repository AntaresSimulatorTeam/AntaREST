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
import type { ApiClient } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

// A row's accessible name starts with the directory name, followed by its hover action labels
function treeRow(page: Page, name: string) {
  return page.getByRole("treeitem", { name: new RegExp(`^${name}`) });
}

// The inline editor is the only textbox of the page (the search field is a searchbox).
// It stays (disabled) until the backend answers, and a new inline edit started meanwhile is lost.
async function typeInlineName(page: Page, name: string) {
  const input = page.getByRole("textbox");
  await expect(input).toBeFocused();
  await input.fill(name);
  await input.press("Enter");
  await expect(input).toBeHidden();
}

// Deleting a root directory deletes its empty subtree
async function deleteDirectoriesByPrefix(api: ApiClient, prefix: string) {
  const roots = (await api.listDirectories()).filter(
    (dir) => dir.name.startsWith(prefix) && dir.parentId === null,
  );
  for (const dir of roots) {
    await api.deleteDirectory(dir.id);
  }
}

test("creates a root directory and a nested subdirectory inline", async ({ page, api }) => {
  const prefix = `e2e-dir-create-${Date.now()}`;
  const rootName = `${prefix}-root`;
  const childName = `${prefix}-child`;

  try {
    await page.goto("/studies");
    await page.getByRole("button", { name: "Create new folder" }).click();
    await typeInlineName(page, rootName);
    const rootRow = treeRow(page, rootName);
    await expect(rootRow).toBeVisible();

    await rootRow.hover();
    await rootRow.getByRole("button", { name: "Add subdirectory" }).click();
    await typeInlineName(page, childName);
    await expect(treeRow(page, childName)).toBeVisible();

    const directories = await api.listDirectories();
    const root = directories.find((dir) => dir.name === rootName);
    expect(root).toMatchObject({ parentId: null });
    expect(directories.find((dir) => dir.name === childName)).toMatchObject({
      parentId: root?.id,
    });
  } finally {
    await deleteDirectoriesByPrefix(api, prefix);
  }
});

test("renames a directory inline", async ({ page, api }) => {
  const prefix = `e2e-dir-rename-${Date.now()}`;
  const dir = await api.createDirectory(`${prefix}-before`);
  const newName = `${prefix}-after`;

  try {
    await page.goto("/studies");
    const row = treeRow(page, dir.name);
    await row.hover();
    await row.getByRole("button", { name: "Rename directory" }).click();
    await typeInlineName(page, newName);

    await expect(treeRow(page, newName)).toBeVisible();
    await expect(row).toBeHidden();
    const directories = await api.listDirectories();
    expect(directories.find((d) => d.id === dir.id)?.name).toBe(newName);
  } finally {
    await api.deleteDirectory(dir.id);
  }
});

test("stars and unstars a directory", async ({ page, api }) => {
  const dir = await api.createDirectory(`e2e-dir-fav-${Date.now()}`);
  const favoriteIds = async () =>
    (await api.listFavoriteDirectories()).map((fav) => fav.directoryId);

  try {
    await page.goto("/studies");
    const row = treeRow(page, dir.name);
    await row.hover();
    await row.getByRole("button", { name: "Add to favorites" }).click();
    await expect(row.getByRole("button", { name: "Remove from favorites" })).toBeVisible();
    await expect.poll(favoriteIds).toContain(dir.id);

    await page.getByRole("button", { name: "Favorites", exact: true }).click();
    const sidebarLink = page.getByRole("link", { name: new RegExp(`^${dir.name}`) });
    await expect(sidebarLink).toBeVisible();

    await row.hover();
    await row.getByRole("button", { name: "Remove from favorites" }).click();
    await expect(sidebarLink).toBeHidden();
    await expect.poll(favoriteIds).not.toContain(dir.id);
  } finally {
    if ((await favoriteIds()).includes(dir.id)) {
      await api.unfavoriteDirectory(dir.id);
    }
    await api.deleteDirectory(dir.id);
  }
});

test("deletes an empty directory after confirmation", async ({ page, api }) => {
  const dir = await api.createDirectory(`e2e-dir-delete-${Date.now()}`);
  const exists = async () => (await api.listDirectories()).some((d) => d.id === dir.id);

  try {
    await page.goto("/studies");
    const row = treeRow(page, dir.name);
    await row.hover();
    await row.getByRole("button", { name: "Delete directory" }).click();
    const dialog = page.getByRole("dialog", { name: "Delete Directory" });
    await expect(dialog).toContainText(dir.name);
    await dialog.getByRole("button", { name: "Delete" }).click();

    await expect(dialog).toBeHidden();
    await expect(row).toBeHidden();
    await expect.poll(exists).toBe(false);
  } finally {
    if (await exists()) {
      await api.deleteDirectory(dir.id);
    }
  }
});

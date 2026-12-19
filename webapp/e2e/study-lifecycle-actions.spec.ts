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

import path from "node:path";
import type { Page } from "@playwright/test";
import type { ApiClient } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

const STA_MINI_ZIP = path.resolve(import.meta.dirname, "../../examples/studies/STA-mini.zip");

async function openStudyAction(page: Page, studyId: string, action: string) {
  await page.goto(`/studies/${studyId}`);
  await page.getByRole("button", { name: "More actions" }).click();
  await page.getByRole("menuitem", { name: action, exact: true }).click();
}

async function deleteStudyIfExists(api: ApiClient, studyId: string) {
  if (await api.studyExists(studyId)) {
    await api.deleteStudy(studyId);
  }
}

test("imports a study archive into a directory and upgrades it", async ({ page, api }) => {
  test.setTimeout(120_000);
  const dir = await api.createDirectory(`e2e-import-${Date.now()}`);
  const findImported = async () =>
    Object.values(await api.listStudies()).find((s) => s.directory_id === dir.id);
  let studyId: string | undefined;

  try {
    await page.goto("/studies");
    await page.getByRole("button", { name: "Import", exact: true }).click();
    const dialog = page.getByRole("dialog", { name: "Import a new study" });
    await dialog.getByRole("option", { name: dir.name }).click();
    // react-dropzone opens the File System Access picker, which Playwright cannot drive
    await dialog.locator('input[type="file"]').setInputFiles(STA_MINI_ZIP);
    await expect(dialog).toBeHidden({ timeout: 60_000 });

    await expect.poll(findImported, { timeout: 30_000 }).toBeDefined();
    const imported = await findImported();
    studyId = imported?.id as string;
    expect(imported).toMatchObject({ name: "STA-mini", managed: true, version: "7.0" });
    // "Open destination after import" shows the destination directory content
    await expect(page.getByText("STA-mini", { exact: true })).toBeVisible();

    await openStudyAction(page, studyId, "Upgrade study");
    const upgradeDialog = page.getByRole("dialog", { name: "Upgrade study" });
    await upgradeDialog.getByRole("combobox", { name: "Version" }).click();
    await page.getByRole("option", { name: "7.1", exact: true }).click();
    await upgradeDialog.getByRole("button", { name: "Upgrade study" }).click();
    await expect(upgradeDialog).toBeHidden();

    const id = studyId;
    await expect
      .poll(async () => (await api.getStudy(id)).version, { timeout: 60_000 })
      .toBe("7.1");
    await expect(page.getByText("v7.1", { exact: true })).toBeVisible();
  } finally {
    if (studyId) {
      await deleteStudyIfExists(api, studyId);
    }
    await api.deleteDirectory(dir.id);
  }
});

test("edits study properties", async ({ page, api, managedStudy }) => {
  const newName = `${managedStudy.name}-renamed`;
  const tag = `e2e-tag-${Date.now()}`;

  await openStudyAction(page, managedStudy.id, "Properties");
  const dialog = page.getByRole("dialog", { name: "Properties" });
  await dialog.getByRole("textbox", { name: "Study name" }).fill(newName);
  const tags = dialog.getByRole("combobox", { name: "Enter a tag" });
  await tags.fill(tag);
  await tags.press("Enter");
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();

  await expect(page.getByRole("navigation").getByRole("link", { name: newName })).toBeVisible();
  await expect(page.getByText(tag, { exact: true })).toBeVisible();
  expect(await api.getStudy(managedStudy.id)).toMatchObject({ name: newName, tags: [tag] });
});

test("copies a study", async ({ page, api, managedStudy }) => {
  const copyName = `${managedStudy.name} (Copy)`;

  await openStudyAction(page, managedStudy.id, "Copy");
  const dialog = page.getByRole("dialog", { name: "Copy" });
  await expect(dialog.getByRole("textbox", { name: "Name" })).toHaveValue(copyName);
  await dialog.getByRole("button", { name: "Copy" }).click();
  await expect(dialog).toBeHidden();

  const copy = await api.waitForStudyByName(copyName);
  try {
    expect(copy.id).not.toBe(managedStudy.id);
    expect(copy).toMatchObject({ managed: true, type: "rawstudy" });
  } finally {
    await api.deleteStudy(copy.id);
  }
});

test("moves a study into a managed directory", async ({ page, api }) => {
  const name = `e2e-move-${Date.now()}`;
  const dir = await api.createDirectory(`${name}-dir`);
  const studyId = await api.createStudy(name);

  try {
    await openStudyAction(page, studyId, "Move");
    const dialog = page.getByRole("dialog", { name: "Move 1 study" });
    await dialog.getByRole("option", { name: dir.name }).click();
    await dialog.getByRole("button", { name: "Move", exact: true }).click();
    await expect(dialog).toBeHidden();

    await expect.poll(async () => (await api.getStudy(studyId)).directory_id).toBe(dir.id);
    // "Open destination after move" shows the directory content
    await expect(page).toHaveURL(/\/studies$/);
    await expect(page.locator(".StudyCard").getByText(name, { exact: true })).toBeVisible();
  } finally {
    await deleteStudyIfExists(api, studyId);
    await api.deleteDirectory(dir.id);
  }
});

test("exports a study as a download", async ({ page, api, managedStudy }) => {
  const before = new Set((await api.listDownloads()).map((d) => d.id));

  await openStudyAction(page, managedStudy.id, "Export");
  const dialog = page.getByRole("dialog", { name: "Export" });
  await dialog.getByRole("button", { name: "Export" }).click();

  await expect
    .poll(async () =>
      (await api.listDownloads()).filter(
        (d) => !before.has(d.id) && d.name.includes(managedStudy.name),
      ),
    )
    .toHaveLength(1);
});

test("archives and unarchives a study", async ({ page, api, managedStudy }) => {
  const isArchived = async () => (await api.getStudy(managedStudy.id)).archived;

  await openStudyAction(page, managedStudy.id, "Archive");
  const unarchive = page.getByRole("button", { name: "Unarchive", exact: true });
  await expect(unarchive).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("link", { name: "Explore" })).toBeHidden();
  await expect.poll(isArchived).toBe(true);

  await unarchive.click();
  await expect(page.getByRole("link", { name: "Explore" })).toBeVisible({ timeout: 30_000 });
  await expect.poll(isArchived).toBe(false);
});

test("deletes a study and returns to the studies list", async ({ page, api }) => {
  const studyId = await api.createStudy(`e2e-delete-${Date.now()}`);

  try {
    await openStudyAction(page, studyId, "Delete");
    await page
      .getByRole("dialog", { name: "Confirmation" })
      .getByRole("button", { name: "Confirm" })
      .click();

    await expect(page).toHaveURL(/\/studies$/);
    expect(await api.studyExists(studyId)).toBe(false);
  } finally {
    await deleteStudyIfExists(api, studyId);
  }
});

test("bulk deletes selected studies", async ({ page, api }) => {
  const prefix = `e2e-batch-${Date.now()}`;
  const names = [`${prefix}-a`, `${prefix}-b`];
  const ids = await Promise.all(names.map((name) => api.createStudy(name)));

  try {
    await page.goto("/studies");
    // Narrow the (virtualized) list down to the two studies
    const search = page.getByPlaceholder("Search");
    await search.fill(prefix);
    await search.press("Enter");

    for (const name of names) {
      const card = page.locator(".StudyCard").filter({ hasText: name });
      await card.hover();
      await card.getByRole("checkbox").check();
    }
    // Selection counter of the batch actions toolbar
    await expect(page.getByText("(2)", { exact: true })).toBeVisible();

    await page.getByRole("button", { name: "Delete", exact: true }).click();
    await page
      .getByRole("dialog", { name: "Confirmation" })
      .getByRole("button", { name: "Confirm" })
      .click();

    for (const name of names) {
      await expect(page.getByText(name, { exact: true })).toBeHidden();
    }
    await expect
      .poll(() => Promise.all(ids.map((id) => api.studyExists(id))))
      .toEqual([false, false]);
  } finally {
    for (const id of ids) {
      await deleteStudyIfExists(api, id);
    }
  }
});

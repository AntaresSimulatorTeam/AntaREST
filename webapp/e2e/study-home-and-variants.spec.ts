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

async function openStudyHome(page: Page, studyId: string) {
  await page.goto(`/studies/${studyId}`);
  // The first load can be slow while parallel tests load the backend
  await expect(page.getByRole("link", { name: "Explore" })).toBeVisible({ timeout: 15_000 });
}

async function editNotes(page: Page, text: string) {
  await page.getByRole("button", { name: "Edit", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Notes" });
  await dialog.locator('[contenteditable="true"]').click();
  await page.keyboard.type(text);
  await dialog.getByRole("button", { name: "Save" }).click();
  await expect(dialog).toBeHidden();
}

test("shows the study header and overview", async ({ page, context, api, managedStudy }) => {
  const { version } = await api.getStudy(managedStudy.id);
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);

  await openStudyHome(page, managedStudy.id);
  await expect(page.getByText(`v${version}`, { exact: true })).toBeVisible();
  await expect(page.getByText("Managed study", { exact: true })).toBeVisible();
  const overview = page.getByRole("list").filter({ hasText: "Disk usage" });
  await expect(overview.getByRole("listitem").filter({ hasText: "Areas" })).toContainText("0");
  await expect(overview.getByRole("listitem").filter({ hasText: "Links" })).toContainText("0");

  await page.getByRole("button", { name: "Copy the study ID" }).click();
  await expect
    .poll(() => page.evaluate(() => navigator.clipboard.readText()))
    .toBe(managedStudy.id);
});

test("edits the study notes", async ({ page, api, managedStudy }) => {
  const text = `e2e note ${Date.now()}`;

  await openStudyHome(page, managedStudy.id);
  await editNotes(page, text);

  await expect(page.getByText(text)).toBeVisible();
  await expect.poll(() => api.getStudyComments(managedStudy.id)).toContain(text);
});

test("creates a variant, navigates the variants tree and lists its commands", async ({
  page,
  api,
  managedStudy,
}) => {
  const variantName = `${managedStudy.name}-variant`;

  await openStudyHome(page, managedStudy.id);
  await page.getByRole("button", { name: "Create new variant" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("textbox", { name: "New variant" }).fill(variantName);
  await dialog.getByRole("button", { name: "Save" }).click();

  await expect(page).not.toHaveURL(`/studies/${managedStudy.id}`);
  await expect(page).toHaveURL(/\/studies\/[0-9a-f-]{36}$/);
  const variantId = page.url().split("/").pop();
  const tree = await api.listVariants(managedStudy.id);
  expect(tree.children.map((child) => child.node)).toEqual([
    expect.objectContaining({ id: variantId, name: variantName, type: "variantstudy" }),
  ]);

  // The variants tree highlights the current study and links to the others
  const referenceNode = page.getByRole("button", { name: managedStudy.name, exact: true });
  const variantNode = page.getByRole("button", { name: variantName, exact: true });
  await expect(variantNode).toHaveAttribute("aria-current", "page");
  await referenceNode.click();
  await expect(page).toHaveURL(`/studies/${managedStudy.id}`);
  await expect(page.getByRole("button", { name: "Commands", exact: true })).toBeHidden();
  await variantNode.click();
  await expect(page).toHaveURL(`/studies/${variantId}`);

  // Editing the notes of a variant records a command
  await editNotes(page, "variant note");
  await expect
    .poll(async () => (await api.listCommands(variantId as string)).map((c) => c.action))
    .toEqual(["replace_comments"]);

  await page.getByRole("button", { name: "Commands", exact: true }).click();
  const drawer = page.getByRole("dialog").filter({ hasText: "COMMANDS" });
  await expect(drawer.getByRole("button", { name: "Generate" })).toBeVisible();
  await expect(drawer.getByRole("heading", { level: 3 })).toHaveCount(1);
  await expect(drawer.getByRole("heading", { level: 3 })).toContainText("replace_comments");
});

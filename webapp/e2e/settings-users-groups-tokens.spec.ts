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
import { RoleType } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

const PASSWORD = "E2ePass123!";

function uniqueName(prefix: string) {
  return `e2e-${prefix}-${Date.now()}-${test.info().parallelIndex}`;
}

function listItem(page: Page, name: string) {
  return page.getByRole("listitem").filter({ hasText: name });
}

async function deleteFromList(page: Page, name: string) {
  await listItem(page, name).getByRole("button", { name: "Delete" }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect(listItem(page, name)).toBeHidden();
}

async function selectOption(page: Page, combobox: string, option: string) {
  await page.getByRole("combobox", { name: combobox }).click();
  await page.getByRole("option", { name: option, exact: true }).click();
}

test("creates a user, grants a group role and deletes the user", async ({ page, api }) => {
  const name = uniqueName("user");
  const group = await api.createGroup(uniqueName("group"));

  try {
    await page.goto("/settings/users");
    await page.getByRole("button", { name: "Create", exact: true }).click();
    const creation = page.getByRole("dialog", { name: "Create user" });
    await creation.getByRole("textbox", { name: "Username" }).fill(name);
    await creation.getByLabel("Password", { exact: true }).fill(PASSWORD);
    await creation.getByLabel("Confirm password").fill(PASSWORD);
    await creation.getByRole("button", { name: "Save" }).click();
    await expect(creation).toBeHidden();

    await expect(listItem(page, name)).toBeVisible();
    const user = (await api.listUsers()).find((u) => u.name === name);
    expect(user).toBeDefined();

    await listItem(page, name).getByRole("button", { name }).click();
    const edition = page.getByRole("dialog", { name: "Edit user" });
    await expect(edition.getByRole("textbox", { name: "Username" })).toHaveValue(name);
    await selectOption(page, "Group", group.name);
    await edition.getByRole("button", { name: "Add", exact: true }).click();
    await edition.getByRole("button", { name: "Save" }).click();
    await expect(edition).toBeHidden();
    await expect
      .poll(async () => (await api.listGroups(true)).find((g) => g.id === group.id)?.users)
      .toContainEqual({ id: user?.id, name, role: RoleType.READER });

    await deleteFromList(page, name);
    await expect.poll(async () => (await api.listUsers()).map((u) => u.name)).not.toContain(name);
  } finally {
    const user = (await api.listUsers()).find((u) => u.name === name);
    if (user) {
      await api.deleteUser(user.id);
    }
    await api.deleteGroup(group.id);
  }
});

test("creates a group with a member and deletes it", async ({ page, api }) => {
  const name = uniqueName("group");
  const member = await api.createUser(uniqueName("member"), PASSWORD);

  try {
    await page.goto("/settings/groups");
    await page.getByRole("button", { name: "Create", exact: true }).click();
    const creation = page.getByRole("dialog", { name: "Create group" });
    await creation.getByRole("textbox", { name: "Name" }).fill(name);
    await selectOption(page, "User", member.name);
    await creation.getByRole("button", { name: "Add", exact: true }).click();
    await creation.getByRole("button", { name: "Save" }).click();
    await expect(creation).toBeHidden();

    await expect(listItem(page, name)).toBeVisible();
    const group = (await api.listGroups(true)).find((g) => g.name === name);
    expect(group?.users).toContainEqual({ ...member, role: RoleType.READER });

    await deleteFromList(page, name);
    await expect.poll(async () => (await api.listGroups()).map((g) => g.name)).not.toContain(name);
  } finally {
    const group = (await api.listGroups()).find((g) => g.name === name);
    if (group) {
      await api.deleteGroup(group.id);
    }
    await api.deleteUser(member.id);
  }
});

test("creates an API token, shows its secret once and revokes it", async ({ page, api }) => {
  const name = uniqueName("token");

  try {
    await page.goto("/settings/tokens");
    await page.getByRole("button", { name: "Create", exact: true }).click();
    const creation = page.getByRole("dialog", { name: "Create token" });
    await creation.getByRole("textbox", { name: "Name" }).fill(name);
    await creation.getByRole("button", { name: "Create" }).click();

    const secret = page.getByRole("dialog", { name: /save the token shown below/ });
    // A JWT: three base64url segments
    await expect(secret).toContainText(/ey[\w-]+\.[\w-]+\.[\w-]+/);
    await secret.getByRole("button", { name: "Ok" }).click();
    await expect(secret).toBeHidden();

    await expect(listItem(page, name)).toBeVisible();
    expect((await api.listBots()).map((b) => b.name)).toContain(name);

    await deleteFromList(page, name);
    await expect.poll(async () => (await api.listBots()).map((b) => b.name)).not.toContain(name);
  } finally {
    const bot = (await api.listBots()).find((b) => b.name === name);
    if (bot) {
      await api.deleteBot(bot.id);
    }
  }
});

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
import { RoleType, type ApiClient } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

// Served by the LDAP stub in `scripts/e2e_backend.py`
const LDAP_USERNAME = "ldap-user";
const LDAP_PASSWORD = "ldap-e2e-password";
const LDAP_USER_NAME = "Ldap User";
const MAPPED_GROUP = { id: "e2e-ldap-group", name: "E2E LDAP Group" };

test.use({ storageState: { cookies: [], origins: [] } });

async function signInWithLdap(page: Page) {
  await page.goto("/login");
  await page.getByLabel("NNI").fill(LDAP_USERNAME);
  await page.getByLabel("Password").fill(LDAP_PASSWORD);
  await page.getByRole("button", { name: "Sign In" }).click();
}

async function getLdapIdentity(api: ApiClient) {
  const users = (await api.listUsers(true)).filter((u) => u.name === LDAP_USER_NAME);
  const groups = await api.listGroups(true);
  return { users, groups, mappedGroup: groups.find((g) => g.id === MAPPED_GROUP.id) };
}

async function expectProvisionedOnce(api: ApiClient) {
  const { users, groups, mappedGroup } = await getLdapIdentity(api);

  expect(users).toHaveLength(1);
  const [user] = users;
  expect(user.roles).toEqual([
    expect.objectContaining({ group_id: MAPPED_GROUP.id, type: RoleType.READER }),
  ]);

  expect(mappedGroup).toMatchObject({
    name: MAPPED_GROUP.name,
    users: [expect.objectContaining({ id: user.id, role: RoleType.READER })],
  });
  expect(groups.map((g) => g.id)).not.toContain("ext-unmapped-group");
  expect(groups.map((g) => g.name)).not.toContain("Unmapped External Group");

  return user.id;
}

test("external LDAP sign-in provisions the user in mapped groups only, once", async ({
  page,
  api,
}) => {
  try {
    await signInWithLdap(page);
    const gdpr = page.getByRole("dialog", { name: "GDPR Notice" });
    await gdpr.getByRole("button", { name: "Accept" }).click();
    await expect(gdpr).toBeHidden();
    await expect(page).toHaveURL(/\/studies$/);

    const userId = await expectProvisionedOnce(api);

    await page.getByRole("button", { name: "Sign Out" }).click();
    await page
      .getByRole("dialog", { name: "Sign Out" })
      .getByRole("button", { name: "Confirm" })
      .click();
    await expect(page).toHaveURL(/\/login/);

    // GDPR acceptance is kept in local storage, so the notice is not shown again
    await signInWithLdap(page);
    await expect(page).toHaveURL(/\/studies$/);
    await expect(gdpr).toBeHidden();

    expect(await expectProvisionedOnce(api)).toBe(userId);
  } finally {
    const { users, mappedGroup } = await getLdapIdentity(api);
    for (const user of users) {
      await api.deleteUser(user.id);
    }
    if (mappedGroup) {
      await api.deleteGroup(mappedGroup.id);
    }
  }
});

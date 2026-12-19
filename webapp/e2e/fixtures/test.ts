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

import { test as base, type Page } from "@playwright/test";
import { E2E_ENV } from "../env";
import { ApiClient, type Area } from "./api";

export async function signIn(page: Page, password: string = E2E_ENV.adminPassword) {
  await page.getByLabel("NNI").fill(E2E_ENV.adminUsername);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign In" }).click();
}

interface Fixtures {
  api: ApiClient;
  managedStudy: { id: string; name: string };
  /** v9.3 study with two linked areas, "Area A" and "Area B". */
  managedStudyWithAreas: { id: string; name: string; areaA: Area; areaB: Area };
}

export const test = base.extend<Fixtures>({
  api: async ({ request }, use) => {
    await use(await ApiClient.authenticate(request, E2E_ENV.adminUsername, E2E_ENV.adminPassword));
  },
  managedStudy: async ({ api }, use, testInfo) => {
    const name = `e2e-${testInfo.testId}-${Date.now()}`;
    const id = await api.createStudy(name);
    await use({ id, name });
    await api.deleteStudy(id);
  },
  managedStudyWithAreas: async ({ api }, use, testInfo) => {
    const name = `e2e-${testInfo.testId}-${Date.now()}`;
    const id = await api.createStudy(name, "9.3");
    try {
      const areaA = await api.createArea(id, "Area A");
      const areaB = await api.createArea(id, "Area B");
      await api.createLink(id, areaA.id, areaB.id);
      await use({ id, name, areaA, areaB });
    } finally {
      await api.deleteStudy(id);
    }
  },
});

export { expect } from "@playwright/test";

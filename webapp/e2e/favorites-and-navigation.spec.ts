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

test("stars a study and jumps to it from the sidebar favorites", async ({
  page,
  api,
  managedStudy,
}) => {
  const favoriteIds = async () => (await api.listFavoriteStudies()).map((fav) => fav.studyId);
  const studyUrl = `/studies/${managedStudy.id}`;
  // Unlike the study breadcrumb link, the sidebar favorite embeds its own star toggle
  const sidebarLink = page
    .getByRole("link", { name: new RegExp(`^${managedStudy.name}`) })
    .filter({ has: page.getByRole("button", { name: /favorites$/ }) });

  try {
    await page.goto(studyUrl);
    await page.getByRole("button", { name: "Add to favorites" }).click();
    await expect(page.getByRole("button", { name: "Remove from favorites" })).toBeVisible();
    await expect.poll(favoriteIds).toContain(managedStudy.id);

    await page.getByRole("link", { name: "Studies", exact: true }).click();
    await expect(page).toHaveURL(/\/studies$/);
    await page.getByRole("button", { name: "Favorites", exact: true }).click();
    await sidebarLink.click();
    await expect(page).toHaveURL(studyUrl);

    // Unstarring from the sidebar also updates the study header toggle
    await sidebarLink.getByRole("button", { name: "Remove from favorites" }).click();
    await expect(sidebarLink).toBeHidden();
    await expect(page.getByRole("button", { name: "Add to favorites" })).toBeVisible();
    await expect.poll(favoriteIds).not.toContain(managedStudy.id);
  } finally {
    if ((await favoriteIds()).includes(managedStudy.id)) {
      await api.unfavoriteStudy(managedStudy.id);
    }
  }
});

test("collapses the sidebar and opens the recent study", async ({ page, managedStudy }) => {
  const studiesLink = page.getByRole("link", { name: "Studies", exact: true });
  const recentStudy = page.getByRole("link", { name: "Recent study" });

  await page.goto("/studies");
  await expect(studiesLink).toBeVisible();
  await expect(recentStudy).toBeHidden();
  const expandedWidth = (await studiesLink.boundingBox())?.width ?? 0;

  await page.getByRole("button", { name: "Reduce" }).click();
  await expect
    .poll(async () => (await studiesLink.boundingBox())?.width)
    .toBeLessThan(expandedWidth);
  await page.getByRole("button", { name: "Reduce" }).click();
  await expect.poll(async () => (await studiesLink.boundingBox())?.width).toBe(expandedWidth);

  await page.goto(`/studies/${managedStudy.id}`);
  await studiesLink.click();
  await expect(page).toHaveURL(/\/studies$/);
  await recentStudy.click();
  await expect(page).toHaveURL(`/studies/${managedStudy.id}`);
});

test("renders the API documentation", async ({ page }) => {
  await page.goto("/apidoc");
  await expect(page.locator(".swagger-ui")).toBeVisible();
  // Rendered from the backend OpenAPI schema
  await expect(page.getByRole("heading", { level: 1, name: /AntaREST/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Manage Studies/ })).toBeVisible();
});

test("renders the 404 page on unknown URLs", async ({ page }) => {
  await page.goto("/does-not-exist-404");
  await expect(page.getByText("Page not found")).toBeVisible();
});

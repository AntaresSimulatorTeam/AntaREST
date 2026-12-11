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

const ECO_OUTPUT = "20201014-1427eco";
const ECO_HELLO_OUTPUT = "20201014-1422eco-hello";

function outputRow(page: Page, outputId: string) {
  return page.getByRole("row").filter({ has: page.getByText(outputId, { exact: true }) });
}

test("lists the seeded outputs and browses one in the results viewer", async ({ page, api }) => {
  const staMini = await api.waitForStudyByName("STA-mini");
  expect((await api.listOutputs(staMini.id)).map((o) => o.id)).toEqual(
    expect.arrayContaining([ECO_OUTPUT, ECO_HELLO_OUTPUT]),
  );

  await page.goto(`/studies/${staMini.id}/explore/outputs`);
  await expect(outputRow(page, ECO_HELLO_OUTPUT)).toBeVisible({ timeout: 15_000 });
  await outputRow(page, ECO_OUTPUT).getByRole("link", { name: ECO_OUTPUT }).click();
  await expect(page).toHaveURL(`/studies/${staMini.id}/explore/outputs/${ECO_OUTPUT}`);

  // Seeded outputs lack some matrices: assert the viewer navigation, not every matrix
  await expect(page.getByRole("tab", { name: "Areas" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: "DE", exact: true })).toBeVisible();

  await page.getByRole("tab", { name: "Links" }).click();
  await expect(page.getByRole("tab", { name: "Links" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("button", { name: "DE", exact: true })).toBeHidden();
  await expect(page.getByRole("button", { name: "DE / FR", exact: true })).toBeVisible();

  await page.getByRole("tab", { name: "Synthesis" }).click();
  for (const item of ["Areas synthesis", "Links synthesis", "Digest", "Thermal synthesis"]) {
    await expect(page.getByRole("button", { name: item, exact: true })).toBeVisible();
  }
});

test("archives and unarchives an output", async ({ page, api }) => {
  test.setTimeout(90_000);
  const staMini = await api.waitForStudyByName("STA-mini");
  // Work on a copy so the shared STA-mini outputs stay untouched
  const studyId = await api.copyStudy(staMini.id, `e2e-outputs-${Date.now()}`, true);
  const isArchived = async () =>
    (await api.listOutputs(studyId)).find((o) => o.id === ECO_OUTPUT)?.archived;

  try {
    await page.goto(`/studies/${studyId}/explore/outputs`);
    const row = outputRow(page, ECO_OUTPUT);
    await expect(row.getByRole("link", { name: ECO_OUTPUT })).toBeVisible({ timeout: 15_000 });

    // Actions stay disabled until the archive task completes: listing outputs earlier can fail
    await row.getByRole("button", { name: "Archive" }).click();
    await expect(row.getByText("Archived", { exact: true })).toBeVisible();
    await expect(row.getByRole("button", { name: "Unarchive" })).toBeEnabled({ timeout: 30_000 });
    expect(await isArchived()).toBe(true);

    await row.getByRole("button", { name: "Unarchive" }).click();
    await expect(row.getByText("Archived", { exact: true })).toBeHidden();
    await expect(row.getByRole("button", { name: "Archive" })).toBeEnabled({ timeout: 30_000 });
    expect(await isArchived()).toBe(false);
    await row.getByRole("link", { name: ECO_OUTPUT }).click();
    await expect(page).toHaveURL(`/studies/${studyId}/explore/outputs/${ECO_OUTPUT}`);
  } finally {
    await api.deleteStudy(studyId);
  }
});

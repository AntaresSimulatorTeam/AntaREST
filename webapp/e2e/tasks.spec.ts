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

import type { ApiClient, Task } from "./fixtures/api";
import { expect, test } from "./fixtures/test";

/** `GET /v1/tasks` also returns the task result, whose value is the copied study ID for `COPY`. */
type TaskWithResult = Task & { result: { success: boolean; returnValue: string | null } | null };

async function waitForTaskResult(api: ApiClient, taskId: string) {
  let task: TaskWithResult | undefined;
  await expect
    .poll(async () => {
      task = (await api.listTasks()).find((t) => t.id === taskId) as TaskWithResult | undefined;
      return task?.result;
    })
    .toBeTruthy();
  return task as TaskWithResult;
}

test("renders the jobs table and cluster metrics", async ({ page }) => {
  await page.goto("/tasks");

  for (const header of ["Jobs", "Type", "Cluster", "Date", "User", "Action"]) {
    await expect(page.getByRole("columnheader", { name: header })).toBeVisible();
  }
  // Launcher `my_local` from the E2E backend config
  await expect(page.getByText("my_local", { exact: true })).toBeVisible();

  const tasksLoaded = page.waitForResponse("**/v1/tasks?**");
  await page.getByRole("button", { name: "Reload tasks" }).click();
  await tasksLoaded;
  await expect(page.getByRole("columnheader", { name: "Jobs" })).toBeVisible();
});

test("lists a study copy task", async ({ page, api }) => {
  const source = await api.waitForStudyByName("STA-mini");
  await page.goto(`/studies/${source.id}`);

  const copyRequest = page.waitForResponse(`**/v1/studies/${source.id}/copy?**`);
  await page.getByRole("button", { name: "Copy to database" }).click();
  const taskId = (await (await copyRequest).json()) as string;

  try {
    // Completed tasks older than 1 minute are hidden on /tasks, so go there right away
    await page.goto("/tasks");
    const row = page
      .getByRole("row")
      .filter({ hasText: `Study STA-mini (${source.id}) copy` })
      .first();
    await expect(row.getByText("Copy", { exact: true })).toBeVisible();

    expect(await waitForTaskResult(api, taskId)).toMatchObject({
      type: "COPY",
      refId: source.id,
      result: { success: true, returnValue: expect.any(String) },
    });
  } finally {
    const copiedStudyId = (await waitForTaskResult(api, taskId)).result?.returnValue;
    if (copiedStudyId) {
      await api.deleteStudy(copiedStudyId);
    }
  }
});

test("lists a study export download and filters by type", async ({ page, api, managedStudy }) => {
  await page.goto(`/studies/${managedStudy.id}`);
  await page.getByRole("button", { name: "More actions" }).click();
  await page.getByRole("menuitem", { name: "Export" }).click();
  const exportRequest = page.waitForResponse(`**/v1/studies/${managedStudy.id}/export?**`);
  await page
    .getByRole("dialog", { name: "Export" })
    .getByRole("button", { name: "Export" })
    .click();
  await exportRequest;

  const downloadName = `Study ${managedStudy.name} (${managedStudy.id}) export`;
  await expect
    .poll(async () => (await api.listDownloads()).find((d) => d.name === downloadName))
    .toMatchObject({ ready: true, failed: false });

  await page.goto("/tasks");
  const row = page.getByRole("row").filter({ hasText: downloadName });
  await expect(row.getByText("Download", { exact: true })).toBeVisible();
  await expect(row.getByRole("button", { name: "Download" })).toBeVisible();

  const typeFilter = page.getByRole("combobox", { name: "Filter by type" });
  await typeFilter.click();
  await page.getByRole("option", { name: "Copy", exact: true }).click();
  await expect(row).toBeHidden();
  await typeFilter.click();
  await page.getByRole("option", { name: "Download", exact: true }).click();
  await expect(row).toBeVisible();

  // A ready download is not running
  const runningOnly = page.getByRole("checkbox", { name: "Running tasks" });
  await runningOnly.check();
  await expect(row).toBeHidden();
  await runningOnly.uncheck();
  await expect(row).toBeVisible();
});

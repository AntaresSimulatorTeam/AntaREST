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

import type { Locator, Page } from "@playwright/test";
import type { ApiClient, JobStatus } from "./fixtures/api";
import { expect, test as base } from "./fixtures/test";

// The E2E backend runs `scripts/e2e_solver_stub.py` as the `my_local` solver, for v7.0 and v9.3 only
const JOB_TIMEOUT = 30_000;

const test = base.extend<{ study93: { id: string; name: string } }>({
  study93: async ({ api }, use, testInfo) => {
    const name = `e2e-${testInfo.testId}-${Date.now()}`;
    const id = await api.createStudy(name, "9.3");
    await use({ id, name });
    await api.deleteStudy(id);
  },
});

// Launches the study from its page with the local launcher and v9.3, and returns the job ID.
async function launchStudy(page: Page, studyId: string, otherOptions?: string) {
  await page.goto(`/studies/${studyId}`);
  await page.getByRole("button", { name: "Launch" }).click();
  const dialog = page.getByRole("dialog", { name: "Study Launch" });
  await expect(dialog.getByRole("combobox", { name: "Cluster" })).toHaveText("my_local");
  await expect(dialog.getByRole("combobox", { name: "Version" })).toHaveText("9.3");
  if (otherOptions) {
    await dialog.getByRole("textbox", { name: "Other options" }).fill(otherOptions);
  }

  const runRequest = page.waitForResponse(`**/v1/launcher/run/${studyId}?**`);
  await dialog.getByRole("button", { name: "Launch" }).click();
  const { job_id: jobId } = (await (await runRequest).json()) as { job_id: string };
  await expect(dialog).toBeHidden();
  return jobId;
}

async function waitForJobStatus(api: ApiClient, jobId: string, status: JobStatus) {
  await expect
    .poll(async () => (await api.getJob(jobId)).status, { timeout: JOB_TIMEOUT })
    .toBe(status);
}

async function expectLogModal(page: Page, row: Locator, button: string, lines: string[]) {
  await row.getByRole("button", { name: button, exact: true }).click();
  const modal = page.getByRole("dialog", { name: "Logs" });
  for (const line of lines) {
    await expect(modal.getByText(line)).toBeVisible();
  }
  await modal.getByRole("button", { name: "Close" }).click();
  await expect(modal).toBeHidden();
}

test("launches a simulation that completes and imports its output", async ({
  page,
  api,
  study93,
}) => {
  test.setTimeout(60_000);
  const jobId = await launchStudy(page, study93.id);
  await waitForJobStatus(api, jobId, "success");

  await page.goto("/tasks");
  const row = page.getByRole("row").filter({ hasText: study93.name });
  await expect(row.getByText("Launch", { exact: true })).toBeVisible();
  await expect(row.getByText("local", { exact: true })).toBeVisible();
  await expect(row.getByRole("button", { name: "Download" })).toBeVisible();
  await expect(row.getByRole("button", { name: "Cancel" })).toBeHidden();

  await expectLogModal(page, row, "Logs", [
    "E2E_SOLVER_STDOUT: fast mode started",
    "E2E_SOLVER_STDOUT: simulation completed",
  ]);
  await expectLogModal(page, row, "Error logs", ["E2E_SOLVER_STDERR: diagnostic notice"]);

  const job = (await api.listJobs(study93.id)).find((j) => j.id === jobId);
  expect(job).toMatchObject({ status: "success", output_id: expect.stringMatching(/eco-e2e$/) });
  const outputIds = (await api.listOutputs(study93.id)).map((o) => o.id);
  expect(outputIds).toContain(job?.output_id);
});

test("streams live logs of a running simulation and cancels it", async ({ page, api, study93 }) => {
  test.setTimeout(60_000);
  const jobId = await launchStudy(page, study93.id, "solver-logs");

  try {
    await waitForJobStatus(api, jobId, "running");

    await page.goto("/tasks");
    const row = page.getByRole("row").filter({ hasText: study93.name });
    const cancel = row.getByRole("button", { name: "Cancel" });
    await expect(cancel).toBeVisible();
    const runningOnly = page.getByRole("checkbox", { name: "Running tasks" });
    await runningOnly.check();
    await expect(row).toBeVisible();
    await runningOnly.uncheck();

    await row.getByRole("button", { name: "Logs", exact: true }).click();
    const modal = page.getByRole("dialog", { name: "Logs" });
    await expect(modal.getByText("E2E_SOLVER_STDOUT: slow mode started")).toBeVisible();
    // The modal fetches the log once on open, so a later tick can only come from the WebSocket stream
    const ticksOnOpen = (await modal.textContent())?.match(/tick \d+/g)?.length ?? 0;
    await expect(modal.getByText(`E2E_SOLVER_STDOUT: tick ${ticksOnOpen + 2}`)).toBeVisible();
    await modal.getByRole("button", { name: "Close" }).click();
    await expect(modal).toBeHidden();

    await cancel.click();
    await page
      .getByRole("dialog", { name: "Confirmation" })
      .getByRole("button", { name: "Confirm" })
      .click();
    await waitForJobStatus(api, jobId, "failed");
    // `kill_job` marks the DB row failed immediately while SIGTERM and log tailing finish asynchronously
    await expect
      .poll(() => api.getJobLog(jobId), { timeout: JOB_TIMEOUT })
      .toContain("E2E_SOLVER_STDOUT: received SIGTERM");

    const jobsLoaded = page.waitForResponse("**/v1/launcher/jobs?**");
    await page.getByRole("button", { name: "Reload tasks" }).click();
    await jobsLoaded;
    await expect(row).toBeVisible();
    await expect(row.getByRole("button", { name: "Cancel" })).toBeHidden();
    await expect(row.getByRole("button", { name: "Download" })).toBeHidden();
    await runningOnly.check();
    await expect(row).toBeHidden();
  } finally {
    // Never let the study teardown race a live solver process
    const { status } = await api.getJob(jobId);
    if (status === "pending" || status === "running") {
      await api.killJob(jobId);
      await expect
        .poll(async () => (await api.getJob(jobId)).status, { timeout: JOB_TIMEOUT })
        .not.toMatch(/^(pending|running)$/);
    }
  }
});

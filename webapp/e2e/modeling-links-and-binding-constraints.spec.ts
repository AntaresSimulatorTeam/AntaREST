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

import type { Response } from "@playwright/test";
import type { ApiClient } from "./fixtures/api";
import { editMatrixCellAndSave, waitForMatrixGrid } from "./fixtures/matrix";
import { expect, test } from "./fixtures/test";

interface RawMatrix {
  data: number[][];
}

async function firstRawCell(api: ApiClient, studyId: string, path: string) {
  return (await api.getRaw<RawMatrix>(studyId, path)).data[0][0];
}

test("edits link properties and time series", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA, areaB } = managedStudyWithAreas;
  await page.goto(`/studies/${studyId}/explore/modeling/links`);
  // The first link opens by default
  await expect(page).toHaveURL(/\/modeling\/links\/.+\/properties$/, { timeout: 15_000 });

  await page.getByRole("switch", { name: "Hurdle costs" }).check();
  const save = page.getByRole("button", { name: "Save" });
  await save.click();
  await expect(save).toBeDisabled();
  await expect
    .poll(() => api.listLinks(studyId))
    .toEqual([expect.objectContaining({ area1: areaA.id, area2: areaB.id, hurdlesCost: true })]);

  await page.getByRole("tab", { name: "Time Series" }).click();
  await expect(page.getByRole("tab", { name: "Parameters" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await editMatrixCellAndSave(page, 7);
  await expect
    .poll(() => firstRawCell(api, studyId, `input/links/${areaA.id}/${areaB.id}_parameters`))
    .toBe(7);

  await page.getByRole("tab", { name: "Capacities" }).click();
  await waitForMatrixGrid(page);
});

test("creates, edits, duplicates and deletes binding constraints", async ({
  page,
  api,
  managedStudyWithAreas,
}) => {
  const { id: studyId, areaA, areaB } = managedStudyWithAreas;
  const name = "e2e constraint";
  const copyName = `${name} (copy)`;
  const findConstraint = async (constraintName: string) =>
    (await api.listBindingConstraints(studyId)).find((bc) => bc.name === constraintName);
  // Creation and duplication both POST under `/bindingconstraints`
  const isConstraintPost = (res: Response) =>
    res.request().method() === "POST" &&
    new URL(res.url()).pathname.startsWith(`/v1/studies/${studyId}/bindingconstraints`);

  await page.goto(`/studies/${studyId}/explore/modeling/binding-constraints`);
  await expect(page.getByText("No Binding Constraints")).toBeVisible({ timeout: 15_000 });

  await page.getByRole("button", { name: "Add", exact: true }).click();
  const creation = page.getByRole("dialog", { name: "New Binding Constraint" });
  await creation.getByRole("textbox", { name: "Name" }).fill(name);
  await creation.getByRole("textbox", { name: "Comments" }).fill("e2e comments");
  // The list updates optimistically: wait for the backend before asserting persistence
  const created = page.waitForResponse(isConstraintPost);
  await creation.getByRole("button", { name: "Save" }).click();
  expect((await created).ok()).toBe(true);
  await expect(page).toHaveURL(/\/binding-constraints\/e2e%20constraint\/parameters$/);
  expect(await findConstraint(name)).toMatchObject({ comments: "e2e comments", terms: [] });

  // Parameters: change the time step and add a link term
  await page.getByRole("combobox", { name: /^Type/ }).click();
  await page.getByRole("option", { name: "Daily" }).click();
  await page.getByRole("button", { name: "Add", exact: true }).nth(1).click();
  await page.getByRole("spinbutton", { name: "Weight" }).fill("2");
  await page.getByRole("combobox", { name: "Area 1" }).click();
  await page.getByRole("option", { name: "Area A" }).click();
  await page.getByRole("combobox", { name: "Area 2" }).click();
  await page.getByRole("option", { name: "Area B" }).click();
  const save = page.getByRole("button", { name: "Save" });
  await save.click();
  await expect(save).toBeDisabled();
  await expect
    .poll(() => findConstraint(name))
    .toMatchObject({
      timeStep: "daily",
      terms: [{ weight: 2, data: { area1: areaA.id, area2: areaB.id } }],
    });

  await page.getByRole("tab", { name: "Time Series" }).click();
  await editMatrixCellAndSave(page, 3);
  await expect
    .poll(() => firstRawCell(api, studyId, `input/bindingconstraints/${name}_eq`))
    .toBe(3);

  await page.getByRole("tab", { name: "Parameters" }).click();
  await page.getByRole("button", { name: "Duplicate" }).click();
  const duplication = page.getByRole("dialog", { name: "Duplicate Binding Constraint" });
  await expect(duplication.getByRole("textbox", { name: "Name" })).toHaveValue(copyName);
  const duplicated = page.waitForResponse(isConstraintPost);
  await duplication.getByRole("button", { name: "Save" }).click();
  expect((await duplicated).ok()).toBe(true);
  await expect(page.getByRole("link", { name: copyName })).toBeVisible();
  await expect
    .poll(() => findConstraint(copyName))
    .toMatchObject({
      timeStep: "daily",
      terms: [{ weight: 2 }],
    });

  await page.getByRole("link", { name: copyName }).click();
  await expect(page.getByRole("textbox", { name: "Name" })).toHaveValue(copyName);
  // Each constraint term also has an icon-only "Delete" button
  await page.getByRole("button", { name: "Delete" }).filter({ hasText: "Delete" }).click();
  await page
    .getByRole("dialog", { name: "Confirmation" })
    .getByRole("button", { name: "Confirm" })
    .click();
  await expect(page.getByRole("link", { name: copyName })).toBeHidden();
  await expect
    .poll(async () => (await api.listBindingConstraints(studyId)).map((bc) => bc.name))
    .toEqual([name]);
});

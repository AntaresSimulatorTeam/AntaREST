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

import { editMatrixCellAndSave, waitForMatrixGrid } from "./fixtures/matrix";
import { expect, test } from "./fixtures/test";

interface RawMatrix {
  data: number[][];
}

const areaUrl = (studyId: string, areaId: string, tab: string) =>
  `/studies/${studyId}/explore/modeling/areas/${encodeURIComponent(areaId)}/${tab}`;

test("edits area properties with undo and redo", async ({ page, api, managedStudyWithAreas }) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  await page.goto(areaUrl(studyId, areaA.id, "properties"));

  const unsupplied = page.getByRole("spinbutton", { name: "Unsupplied", exact: true });
  // The first load can be slow while parallel tests load the backend
  await expect(unsupplied).toHaveValue("0", { timeout: 15_000 });
  const undo = page.getByRole("button", { name: "Undo" });
  const redo = page.getByRole("button", { name: "Redo" });
  const save = page.getByRole("button", { name: "Save" });

  await unsupplied.fill("1500");
  await page.getByRole("switch", { name: "Non dispatch. power" }).uncheck();
  await save.click();
  await expect(save).toBeDisabled();
  await expect
    .poll(() => api.getAreaProperties(studyId, areaA.id))
    .toMatchObject({
      energyCostUnsupplied: 1500,
      nonDispatchPower: false,
    });

  // The undo history holds submitted states
  await undo.click();
  await expect(unsupplied).toHaveValue("0");
  await expect(page.getByRole("switch", { name: "Non dispatch. power" })).toBeChecked();
  await redo.click();
  await expect(unsupplied).toHaveValue("1500");
  await undo.click();
  await expect(unsupplied).toHaveValue("0");
  await save.click();
  await expect(save).toBeDisabled();
  await expect
    .poll(() => api.getAreaProperties(studyId, areaA.id))
    .toMatchObject({
      energyCostUnsupplied: 0,
      nonDispatchPower: true,
    });
});

test("loads the area time series and saves a matrix edit", async ({
  page,
  api,
  managedStudyWithAreas,
}) => {
  const { id: studyId, areaA } = managedStudyWithAreas;
  // Wind and Solar tabs only exist when renewables are not modelled as clusters
  await api.updateAdvancedParameters(studyId, { renewableGenerationModelling: "aggregated" });

  await page.goto(areaUrl(studyId, areaA.id, "load"));
  await expect(page.getByRole("tab", { name: "Load" })).toHaveAttribute("aria-selected", "true", {
    timeout: 15_000,
  });
  await waitForMatrixGrid(page);
  // Load shows aggregate columns next to the time series (canvas a11y table, hidden from roles)
  await expect(page.locator('canvas th[role="columnheader"]', { hasText: "Avg" })).toBeAttached();

  await editMatrixCellAndSave(page, 42);
  await expect
    .poll(async () => {
      const raw = await api.getRaw<RawMatrix>(studyId, `input/load/series/load_${areaA.id}`);
      return raw.data[0][0];
    })
    .toBe(42);

  for (const tab of ["Wind", "Solar", "Misc. Gen."]) {
    await page.getByRole("tab", { name: tab }).click();
    await expect(page.getByRole("tab", { name: tab })).toHaveAttribute("aria-selected", "true");
    await waitForMatrixGrid(page);
  }
});

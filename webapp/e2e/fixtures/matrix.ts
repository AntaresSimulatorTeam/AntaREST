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

import { expect, type Locator, type Page } from "@playwright/test";

// Glide Data Grid draws cells on a canvas but mirrors them in an accessibility table
// inside it: target cells through that table instead of pixel offsets.
const editableCell = 'td[role="gridcell"][aria-readonly="false"]';

// Waits for a `<Matrix>` grid with loaded data (loading cells are read-only)
export async function waitForMatrixGrid(container: Page | Locator) {
  const canvas = container.locator(`canvas:has(${editableCell})`).first();
  await expect(canvas).toBeVisible();
  return canvas;
}

// Pastes `value` into the first editable cell of a `<Matrix>` grid, then saves.
// Going through the matrix paste listener avoids the cell editor overlay.
export async function editMatrixCellAndSave(
  page: Page,
  value: number | string,
  { container }: { container?: Locator } = {},
) {
  const root = container ?? page;
  const canvas = await waitForMatrixGrid(root);
  const cell = canvas.locator(editableCell).first();

  // Focusing the canvas first prevents Glide from hijacking the initial focus onto column 0
  await canvas.focus();
  // Focusing a cell of the accessibility table selects it in the grid
  await cell.focus();
  await expect(cell).toHaveAttribute("aria-selected", "true");

  await page.evaluate((text) => {
    const clipboardData = new DataTransfer();
    clipboardData.setData("text/plain", text);
    window.dispatchEvent(new ClipboardEvent("paste", { clipboardData }));
  }, String(value));

  const save = root.getByRole("button", { name: "Save" });
  await expect(save).toBeEnabled();
  await save.click();
  await expect(save).toBeDisabled();
}

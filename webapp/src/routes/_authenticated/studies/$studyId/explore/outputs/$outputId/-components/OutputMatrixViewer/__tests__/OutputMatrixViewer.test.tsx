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

import "../../../../-shared/__tests__/setup";

import { CELL_CONTENT_PADDING } from "@/components/Matrix/shared/constants";
import type { ResultMatrixDTO } from "@/components/Matrix/shared/types";
import matrixFilters from "@/redux/ducks/matrixFilters";
import { getStudyMatrixIndex } from "@/services/api/matrix";
import { getStudyData } from "@/services/api/study";
import { measureTextWidth } from "@/utils/domUtils";
import { CompactSelection, type DataEditorProps } from "@glideapps/glide-data-grid";
import { configureStore } from "@reduxjs/toolkit";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Provider } from "react-redux";
import OutputMatrixViewer from "..";
import { output } from "../../../../-shared/__tests__/fixtures";

vi.mock("@/services/api/matrix", () => ({ getStudyMatrixIndex: vi.fn() }));
vi.mock("@/services/api/study", () => ({ getStudyData: vi.fn() }));
vi.mock("@/utils/domUtils", () => ({ measureTextWidth: (text: string) => text.length * 7 }));

let editor: DataEditorProps;

vi.mock("@glideapps/glide-data-grid", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@glideapps/glide-data-grid")>()),
  DataEditor: (props: DataEditorProps) => {
    editor = props;

    return null;
  },
}));

afterEach(() => {
  vi.restoreAllMocks();
});

async function renderAnnualMatrix(matrix: ResultMatrixDTO) {
  const user = userEvent.setup();
  const store = configureStore({ reducer: { matrixFilters } });

  // Select menus and the search popover need a measurable anchor in jsdom.
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 200, 30),
  );

  vi.mocked(getStudyData).mockResolvedValue(matrix);
  vi.mocked(getStudyMatrixIndex).mockResolvedValue({
    start_date: "2026-01-01",
    steps: 1,
    level: "annual",
    first_week_size: 7,
  });

  render(
    <Provider store={store}>
      <OutputMatrixViewer
        studyId="study"
        output={{ ...output, outputType: "LEGACY", byYear: true, nbYears: 12 }}
        item={{
          id: "north%south",
          name: "North / South",
          label: "North / South",
          area1: "north",
          area2: "south",
        }}
      />
    </Provider>,
  );

  await screen.findByText("Nb");

  return user;
}

test("Enter loads the selected year immediately and returning to synthesis resets it", async () => {
  const user = await renderAnnualMatrix({
    columns: [["LOAD", "MW", "EXP"]],
    data: [[2]],
  });
  const mode = screen.getByRole("combobox", { name: "study.outputs.monteCarlo" });

  await user.click(mode);
  await user.click(screen.getByRole("option", { name: "Year by year" }));
  const year = screen.getByRole("spinbutton", { name: "global.year" });

  expect(year).toHaveValue(1);

  await user.clear(year);
  await user.type(year, "12{Enter}");

  expect(year).toHaveFocus();
  expect(getStudyData).toHaveBeenLastCalledWith("study", expect.stringContaining("/mc-ind/00012/"));

  await user.click(mode);
  await user.click(screen.getByRole("option", { name: "Synthesis" }));

  expect(getStudyData).toHaveBeenLastCalledWith("study", expect.stringContaining("/mc-all/"));
});

test("only visible results are available for copying and included in row statistics", async () => {
  const user = await renderAnnualMatrix({
    columns: [
      ["LOAD", "MW", "MAX"],
      ["COST", "Euro", "EXP"],
      ["COST", "Euro", "MAX"],
    ],
    data: [[2, 20, 45]],
  });

  await user.click(screen.getByRole("button", { name: "study.outputs.searchVariables" }));
  await user.keyboard("COST");
  await user.click(screen.getByRole("checkbox", { name: "exp" }));
  act(() =>
    editor.onGridSelectionChange?.({
      rows: CompactSelection.fromSingleSelection(0),
      columns: CompactSelection.empty(),
    }),
  );

  expect(editor.columns.map(({ title }) => title)).toEqual(["Date", "max"]);
  expect(editor.getCellContent([1, 0])).toMatchObject({ data: 45 });
  expect(screen.getByText("Nb").nextElementSibling).toHaveTextContent("1");
  expect(screen.getByText("Total").nextElementSibling).toHaveTextContent("45");
});

test("keeps large costs readable when filtering statistics narrows a result group", async () => {
  const cost = 3_573_604_931;
  const user = await renderAnnualMatrix({
    columns: [
      ["OP. COST", "Euro", "EXP"],
      ["OP. COST", "Euro", "STD"],
      ["OP. COST", "Euro", "MIN"],
      ["OP. COST", "Euro", "MAX"],
    ],
    data: [[cost, 0, cost, cost]],
  });

  await user.click(screen.getByRole("checkbox", { name: "std" }));
  await user.click(screen.getByRole("checkbox", { name: "min" }));

  expect(editor.columns.map(({ title }) => title)).toEqual(["Date", "exp", "max"]);

  const valueWidth = measureTextWidth("3 573 604 931") + CELL_CONTENT_PADDING;

  for (const column of editor.columns.slice(1)) {
    expect("width" in column ? column.width : 0).toBeGreaterThanOrEqual(valueWidth);
  }
});

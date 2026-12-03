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

import type {
  ScenarioBuilder,
  ScenarioGroup,
} from "@/services/api/studies/gems/scenarioBuilder/types";
import { GridCellKind, type Item, type NumberCell } from "@glideapps/glide-data-grid";
import * as R from "ramda";
import type { ScenarioGroupForm, ScenarioGroupsForm } from "./-types";

/**
 * Returns a number cell restricted to non-negative integers (required for scenario mappings).
 *
 * Note: `allowNegative` and `fixedDecimals` only restrict typing. Pasted values aren't filtered
 * (e.g. "-1" or "1.5" are accepted), so they are reported on save rather than silently replaced
 * (e.g. with `transformCellValue`).
 *
 * @param _ - The cell location (unused).
 * @param cellData - The value of the cell.
 * @returns A number GridCell.
 */
export function getCellContent(_: Item, cellData: number) {
  return {
    kind: GridCellKind.Number,
    data: cellData,
    displayData: cellData.toString(),
    allowOverlay: true,
    contentAlign: "right",
    thousandSeparator: " ",
    allowNegative: false,
    fixedDecimals: 0,
  } satisfies NumberCell;
}

////////////////////////////////////////////////////////////////
// Adapters
////////////////////////////////////////////////////////////////

function adaptScenarioGroupDtoToForm(scenarioGroup: ScenarioGroup): ScenarioGroupForm {
  return scenarioGroup.reduce((acc, value) => {
    acc[value.mcScenario.toString()] = value.timeSeriesIndex;
    return acc;
  }, {} as ScenarioGroupForm);
}

export function adaptScenarioGroupsDtoToForm(
  scenarioGroups: ScenarioBuilder["scenarioGroups"],
): ScenarioGroupsForm {
  return R.mapObjIndexed(adaptScenarioGroupDtoToForm, scenarioGroups);
}

export function adaptScenarioGroupFormToDto(
  scenarioGroupForm: Partial<ScenarioGroupForm>,
): ScenarioGroup {
  return Object.entries(scenarioGroupForm)
    .map(([mcScenario, timeSeriesIndex]) => {
      if (timeSeriesIndex === undefined) {
        return null;
      }

      return {
        mcScenario: Number(mcScenario),
        timeSeriesIndex,
      };
    })
    .filter(Boolean);
}

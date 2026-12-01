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
import * as R from "ramda";
import type { ScenarioGroupForm, ScenarioGroupsForm } from "./-types";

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

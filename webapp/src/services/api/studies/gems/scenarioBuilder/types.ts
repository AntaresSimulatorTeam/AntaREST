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

import type z from "zod";
import { scenarioBuilderSchema, scenarioGroupSchema } from "./schemas";

export type ScenarioGroup = z.infer<typeof scenarioGroupSchema>;

export type ScenarioBuilder = z.infer<typeof scenarioBuilderSchema>;

////////////////////////////////////////////////////////////////
// Request Params
////////////////////////////////////////////////////////////////

export interface GetScenarioBuilderParams {
  studyId: string;
}

export interface ScenarioGroupParams {
  studyId: string;
  scenarioGroupName: string;
}

export interface CreateScenarioGroupParams extends ScenarioGroupParams {
  value: ScenarioGroup;
}

export interface UpdateScenarioGroupParams extends ScenarioGroupParams {
  value: ScenarioGroup;
}

export type DeleteScenarioGroupParams = ScenarioGroupParams;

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

import client from "@/services/api/client";
import { format } from "@/utils/stringUtils";
import { scenarioBuilderSchema, scenarioGroupNameSchema, scenarioGroupSchema } from "./schemas";
import type {
  CreateScenarioGroupParams,
  DeleteScenarioGroupParams,
  GetScenarioBuilderParams,
  UpdateScenarioGroupParams,
} from "./types";

const URL = "/v1/studies/{studyId}/gems/scenario-builder";

export async function getScenarioBuilder({ studyId }: GetScenarioBuilderParams) {
  const { data } = await client.get(format(URL, { studyId }));
  return scenarioBuilderSchema.parse(data);
}

export async function createScenarioGroup({
  studyId,
  scenarioGroupName,
  value,
}: CreateScenarioGroupParams) {
  const url = format(URL, { studyId });
  const { data } = await client.post(url, scenarioGroupSchema.parse(value), {
    params: { scenario_group: scenarioGroupNameSchema.parse(scenarioGroupName) },
  });
  return scenarioGroupSchema.parse(data);
}

export async function updateScenarioGroup({
  studyId,
  scenarioGroupName,
  value,
}: UpdateScenarioGroupParams) {
  const url = format(URL, { studyId });
  const { data } = await client.put(url, scenarioGroupSchema.parse(value), {
    params: { scenario_group: scenarioGroupName },
  });
  return scenarioGroupSchema.parse(data);
}

export async function deleteScenarioGroup({
  studyId,
  scenarioGroupName,
}: DeleteScenarioGroupParams) {
  const url = format(URL, { studyId });
  await client.delete(url, { params: { scenario_group: scenarioGroupName } });
}

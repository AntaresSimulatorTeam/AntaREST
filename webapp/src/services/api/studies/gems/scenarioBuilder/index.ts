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
import { scenarioBuilderSchema, scenarioGroupNameSchema, scenarioGroupSchema } from "./schemas";
import type {
  CreateScenarioGroupParams,
  DeleteScenarioGroupParams,
  GetScenarioBuilderParams,
  UpdateScenarioGroupParams,
} from "./types";

/**
 * GET /v1/studies/{studyId}/gems/scenario-builder - Gets the GEMS scenario builder of a study.
 *
 * @param params - Parameters.
 * @param params.studyId - The ID of the study.
 * @returns The scenario builder.
 * @throws If the response doesn't match the expected schema.
 */
export async function getScenarioBuilder({ studyId }: GetScenarioBuilderParams) {
  const { data } = await client.get(`/v1/studies/${studyId}/gems/scenario-builder`);
  return scenarioBuilderSchema.parse(data);
}

/**
 * POST /v1/studies/{studyId}/gems/scenario-builder - Creates a scenario group.
 *
 * @param params - Parameters.
 * @param params.studyId - The ID of the study.
 * @param params.scenarioGroupName - The name of the scenario group.
 * @param params.value - The mappings for the scenario group.
 * @returns The mappings of the created scenario group.
 * @throws If the params or response doesn't match the expected schema.
 */
export async function createScenarioGroup({
  studyId,
  scenarioGroupName,
  value,
}: CreateScenarioGroupParams) {
  const { data } = await client.post(
    `/v1/studies/${studyId}/gems/scenario-builder`,
    scenarioGroupSchema.parse(value),
    { params: { scenario_group: scenarioGroupNameSchema.parse(scenarioGroupName) } },
  );
  return scenarioGroupSchema.parse(data);
}

/**
 * PUT /v1/studies/{studyId}/gems/scenario-builder - Updates the mappings of a scenario group.
 *
 * It's a partial update: MC scenarios omitted from `value` keep their current mapping,
 * so only the changed ones need to be sent.
 *
 * @param params - Parameters.
 * @param params.studyId - The ID of the study.
 * @param params.scenarioGroupName - The name of the scenario group.
 * @param params.value - The mappings to update.
 * @returns The mappings of the updated scenario group.
 * @throws If the response doesn't match the expected schema.
 */
export async function updateScenarioGroup({
  studyId,
  scenarioGroupName,
  value,
}: UpdateScenarioGroupParams) {
  const { data } = await client.put(`/v1/studies/${studyId}/gems/scenario-builder`, value, {
    params: { scenario_group: scenarioGroupName },
  });
  return scenarioGroupSchema.parse(data);
}

/**
 * DELETE /v1/studies/{studyId}/gems/scenario-builder - Deletes a scenario group.
 *
 * Note: the components associated with this scenario group are detached from it.
 *
 * @param params - Parameters.
 * @param params.studyId - The ID of the study.
 * @param params.scenarioGroupName - The name of the scenario group.
 */
export async function deleteScenarioGroup({
  studyId,
  scenarioGroupName,
}: DeleteScenarioGroupParams) {
  await client.delete(`/v1/studies/${studyId}/gems/scenario-builder`, {
    params: { scenario_group: scenarioGroupName },
  });
}

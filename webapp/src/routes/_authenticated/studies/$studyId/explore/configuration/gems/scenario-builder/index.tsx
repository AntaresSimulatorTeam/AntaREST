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

import DataGridForm from "@/components/DataGridForm";
import type { DataGridFormSubmitData, RowAppendedParams } from "@/components/DataGridForm/types";
import DataGridSkeleton from "@/components/DataGridSkeleton";
import ViewWrapper from "@/components/page/ViewWrapper";
import useDialog from "@/hooks/useDialog";
import {
  createScenarioGroup,
  deleteScenarioGroup,
  getScenarioBuilder,
  updateScenarioGroup,
} from "@/services/api/studies/gems/scenarioBuilder";
import { scenarioGroupNameSchema } from "@/services/api/studies/gems/scenarioBuilder/schemas";
import AddCircleIcon from "@mui/icons-material/AddCircle";
import { createFileRoute } from "@tanstack/react-router";
import * as R from "ramda";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import z from "zod";
import useStudy from "../../../../-hooks/useStudy";
import { getGeneralFormFields } from "../../general/-utils";
import { FORBIDDEN_NAMES } from "./-constants";
import type { ScenarioGroupForm, ScenarioGroupsForm } from "./-types";
import { adaptScenarioGroupFormToDto, adaptScenarioGroupsDtoToForm } from "./-utils";

export const Route = createFileRoute(
  "/_authenticated/studies/$studyId/explore/configuration/gems/scenario-builder/",
)({
  loader: async ({ params: { studyId } }) => {
    const [scenarioBuilder, { nbYears }] = await Promise.all([
      getScenarioBuilder({ studyId }),
      getGeneralFormFields(studyId),
    ]);

    return {
      defaultData: adaptScenarioGroupsDtoToForm(scenarioBuilder.scenarioGroups),
      mcScenarioCount: nbYears,
    };
  },
  staleTime: 0, // Force refetch on each visit
  component: ScenarioBuilder,
  pendingComponent: () => (
    <ViewWrapper>
      <DataGridSkeleton />
    </ViewWrapper>
  ),
});

function ScenarioBuilder() {
  const { defaultData, mcScenarioCount } = Route.useLoaderData();
  const isLoading = Route.useMatch({ select: (match) => match.isFetching !== false });
  const updatedAt = Route.useMatch({ select: (match) => match.updatedAt });
  const study = useStudy();
  const { prompt } = useDialog();
  const { t } = useTranslation();

  const columns = useMemo(() => {
    return Array.from({ length: mcScenarioCount }, (_, mcScenario) => ({
      id: mcScenario.toString(),
      title: t("study.configuration.gems.tab.scenarioBuilder.column", {
        number: mcScenario + 1,
      }),
    }));
  }, [mcScenarioCount, t]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleRowAppended = async ({ appendRow, data }: RowAppendedParams<ScenarioGroupsForm>) => {
    const value = await prompt({
      title: t("study.configuration.gems.tab.scenarioBuilder.dialog.add.title"),
      titleIcon: AddCircleIcon,
      field: {
        label: t("study.configuration.gems.tab.scenarioBuilder.scenarioGroup"),
        // Spaces are not allowed
        setValueAs: (v) => v.trim(),
        validate: (v) => {
          if (Object.hasOwn(data, v)) {
            return t("form.field.alreadyExists");
          }

          if (FORBIDDEN_NAMES.includes(v)) {
            return t("form.field.notAllowedValue");
          }

          const result = scenarioGroupNameSchema.safeParse(v);
          if (result.success) {
            return true;
          }

          return z.prettifyError(result.error);
        },
      },
    });

    if (!value) {
      return;
    }

    const newRow = R.range(0, mcScenarioCount).reduce((acc, mcScenario) => {
      // Default value same as the API
      acc[mcScenario.toString()] = mcScenario;
      return acc;
    }, {} as ScenarioGroupForm);

    return appendRow(value, newRow);
  };

  const handleSubmit = async ({
    changes,
    markAsSaved,
  }: DataGridFormSubmitData<ScenarioGroupsForm>) => {
    const { added, updated, deleted } = changes;
    const studyId = study.id;

    // Each row is marked as saved as soon as its request succeeds, so if another
    // request fails, it won't be included again in the next submit's changes
    const save = (scenarioGroupName: string, request: Promise<unknown>) =>
      request.then(() => markAsSaved(scenarioGroupName));

    const requests = [
      ...Object.entries(added).flatMap(([scenarioGroupName, scenarioGroup]) =>
        scenarioGroup
          ? save(
              scenarioGroupName,
              createScenarioGroup({
                studyId,
                scenarioGroupName,
                value: adaptScenarioGroupFormToDto(scenarioGroup),
              }),
            )
          : [],
      ),
      ...Object.entries(updated).flatMap(([scenarioGroupName, scenarioGroup]) =>
        scenarioGroup
          ? save(
              scenarioGroupName,
              updateScenarioGroup({
                studyId,
                scenarioGroupName,
                value: adaptScenarioGroupFormToDto(scenarioGroup),
              }),
            )
          : [],
      ),
      ...deleted.map((scenarioGroupName) =>
        save(scenarioGroupName, deleteScenarioGroup({ studyId, scenarioGroupName })),
      ),
    ];

    // Wait for all requests (even if some fail), then rethrow the first error
    // so the form displays it
    const results = await Promise.allSettled(requests);

    const failure = results.find(
      (result): result is PromiseRejectedResult => result.status === "rejected",
    );

    if (failure) {
      throw failure.reason;
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <ViewWrapper>
      <DataGridForm
        key={updatedAt}
        defaultData={defaultData}
        columns={columns}
        onRowAppended={handleRowAppended}
        trailingRowOptions={{
          hint: t("dataGrid.newRow"),
          sticky: true,
          targetColumn: 0,
        }}
        onSubmit={handleSubmit}
        isLoading={isLoading}
        allowRowDeletion
      />
    </ViewWrapper>
  );
}

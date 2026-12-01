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
import { GridCellKind, type Item, type NumberCell } from "@glideapps/glide-data-grid";
import AddCircleIcon from "@mui/icons-material/AddCircle";
import { DialogContentText } from "@mui/material";
import { createFileRoute } from "@tanstack/react-router";
import * as R from "ramda";
import { useCallback, useMemo } from "react";
import { useTranslation } from "react-i18next";
import zod from "zod";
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
      width: 110,
      title: t("study.configuration.gems.tab.scenarioBuilder.column", {
        number: mcScenario + 1,
      }),
    }));
  }, [mcScenarioCount, t]);

  ////////////////////////////////////////////////////////////////
  // Content
  ////////////////////////////////////////////////////////////////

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
  const getCellContent = useCallback((_: Item, cellData: number) => {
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
  }, []);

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
          if (!v) {
            return t("form.field.required");
          }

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

          return zod.prettifyError(result.error);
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
    const errors: unknown[] = [];

    // Each row is marked as saved as soon as its request succeeds, so if a later request fails,
    // it won't be included again in the next submit's changes. Errors don't stop the other rows.
    const save = async (scenarioGroupName: string, request: Promise<unknown>) => {
      try {
        await request;
        markAsSaved(scenarioGroupName);
      } catch (error) {
        errors.push(error);
      }
    };

    // Requests run one at a time (`await` in the loops): concurrent writes on a variant can
    // corrupt its command history with SQLite (the default database), which ignores `FOR UPDATE`
    for (const [scenarioGroupName, scenarioGroup] of Object.entries(added)) {
      if (scenarioGroup) {
        const value = adaptScenarioGroupFormToDto(scenarioGroup);
        await save(scenarioGroupName, createScenarioGroup({ studyId, scenarioGroupName, value }));
      }
    }

    for (const [scenarioGroupName, scenarioGroup] of Object.entries(updated)) {
      if (scenarioGroup) {
        const value = adaptScenarioGroupFormToDto(scenarioGroup);
        await save(scenarioGroupName, updateScenarioGroup({ studyId, scenarioGroupName, value }));
      }
    }

    for (const scenarioGroupName of deleted) {
      await save(scenarioGroupName, deleteScenarioGroup({ studyId, scenarioGroupName }));
    }

    if (errors.length > 0) {
      throw errors[0];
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
        getCellContent={getCellContent}
        onRowAppended={handleRowAppended}
        trailingRowOptions={{
          hint: t("dataGrid.newRow"),
          sticky: true,
          targetColumn: 0,
        }}
        onSubmit={handleSubmit}
        getRowDeletionConfirmation={(rowsToDelete) => ({
          content: (
            <DialogContentText sx={{ whiteSpace: "pre-line" }}>
              {t("study.configuration.gems.tab.scenarioBuilder.dialog.delete.confirm", {
                count: rowsToDelete.length,
                names: rowsToDelete,
              })}
            </DialogContentText>
          ),
        })}
        isLoading={isLoading}
        allowRowDeletion
      />
    </ViewWrapper>
  );
}

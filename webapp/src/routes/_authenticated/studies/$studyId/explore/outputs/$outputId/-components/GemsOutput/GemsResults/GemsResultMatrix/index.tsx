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

import FilterableMatrixGrid from "@/components/Matrix/components/FilterableMatrixGrid";
import type { MatrixFilterHandle } from "@/components/Matrix/components/MatrixFilter/types";
import { isNonEmptyMatrix } from "@/components/Matrix/shared/types";
import SimpleLoader from "@/components/loaders/SimpleLoader";
import EmptyView from "@/components/page/EmptyView";
import ErrorView from "@/components/page/ErrorView";
import RefetchErrorAlert from "@/components/queries/RefetchErrorAlert";
import useThemeColorScheme from "@/hooks/useThemeColorScheme";
import type {
  GemsViewMatrix,
  GemsViewMatrixParams,
} from "@/services/api/studies/outputs/gemsViews/types";
import { getErrorMessage } from "@/utils/apiUtils";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Box, Button, Stack } from "@mui/material";
import type { UseQueryResult } from "@tanstack/react-query";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { ZodError } from "zod";
import NoMatchingColumns from "../../../NoMatchingColumns";
import { getResultGrid } from "./adapter";

interface Props {
  ref: React.Ref<MatrixFilterHandle>;
  params: GemsViewMatrixParams;
  query: Pick<
    UseQueryResult<GemsViewMatrix>,
    "data" | "error" | "isFetching" | "isRefetchError" | "refetch"
  >;
  data?: GemsViewMatrix;
  onResetFilters: VoidFunction;
}

function GemsResultMatrix({ ref, params, query, data, onResetFilters }: Props) {
  const { t } = useTranslation();
  const { isDarkMode } = useThemeColorScheme();
  const { error: queryError, isFetching, isRefetchError, refetch } = query;
  const error =
    queryError instanceof ZodError ? new Error(t("study.outputs.gems.invalidMatrix")) : queryError;
  const dateTitle = t("global.date");
  const grid = useMemo(
    () => data && getResultGrid(data, isDarkMode, dateTitle),
    [data, isDarkMode, dateTitle],
  );

  // Column filters are positional. Only carry them across compatible result layouts.
  const filterKey = useMemo(
    () =>
      JSON.stringify([
        "gems",
        params.outputId,
        params.viewId,
        params.mcYear === undefined,
        data?.index,
        data?.columns,
      ]),
    [params.outputId, params.viewId, params.mcYear, data],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  const retry = (
    <Button color="inherit" disabled={isFetching} onClick={() => void refetch()}>
      {t("global.retry")}
    </Button>
  );

  if (!grid) {
    return error ? (
      <ErrorView error={getErrorMessage(error)} primaryActions={retry} />
    ) : (
      <SimpleLoader message="global.loading" />
    );
  }

  return (
    <Stack direction="column" sx={{ height: 1 }}>
      <RefetchErrorAlert isRefetchError={isRefetchError} error={error} action={retry} />
      <Box sx={{ flex: 1, minHeight: 0 }}>
        {isNonEmptyMatrix(grid.data) ? (
          <FilterableMatrixGrid
            key={filterKey}
            ref={ref}
            filterPersistence={{ studyId: params.studyId, key: filterKey }}
            columns={grid.columns}
            data={grid.data}
            rows={grid.data.length}
            rowHeaders={grid.rowHeaders}
            dateTime={grid.dateTime}
            timeFrequency={grid.dateTime?.level}
            readOnly
          />
        ) : query.data?.data.length ? (
          <NoMatchingColumns
            title={t("study.outputs.gems.noMatchingMetrics")}
            onReset={onResetFilters}
          />
        ) : (
          <EmptyView title={t("global.noData")} icon={GridOffIcon} />
        )}
      </Box>
    </Stack>
  );
}

export default GemsResultMatrix;

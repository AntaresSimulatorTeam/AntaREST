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

import MatrixFilterButton from "@/components/Matrix/components/MatrixFilter/MatrixFilterButton";
import type { MatrixFilterHandle } from "@/components/Matrix/components/MatrixFilter/types";
import SimpleLoader from "@/components/loaders/SimpleLoader";
import ErrorView from "@/components/page/ErrorView";
import RefetchErrorAlert from "@/components/queries/RefetchErrorAlert";
import { flexContentSx } from "@/components/styles";
import { outputQueries } from "@/queries/outputs/queries";
import type { GemsViewMatrixParams } from "@/services/api/studies/outputs/gemsViews/types";
import { getErrorMessage } from "@/utils/apiUtils";
import { Box, Button } from "@mui/material";
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { ZodError } from "zod";
import NoMatchingColumns from "../../../NoMatchingColumns";
import OutputColumnSearch from "../../../OutputColumnSearch";
import OutputStatisticsFilter from "../../../OutputStatisticsFilter";
import OutputToolbar from "../../../OutputToolbar";
import GemsResultSelectors, { type GemsResultSelectorProps } from "../GemsResultSelectors";
import GemsResultGrid from "./GemsResultGrid";
import useResultFilters from "./useResultFilters";
import useResultGrid from "./useResultGrid";

interface Props {
  params: GemsViewMatrixParams;
  selectors: Omit<GemsResultSelectorProps, "onYearPendingChange">;
}

function GemsResultMatrix({ params, selectors }: Props) {
  const { t } = useTranslation();
  const matrix = useQuery(outputQueries.gemsViewMatrix(params));
  const filters = useResultFilters(matrix.data?.columns);
  const grid = useResultGrid(matrix.data, filters.searchTerms, filters.selectedStatistics);
  const noMatches = grid?.columnIndices?.length === 0;

  const [matrixFilter, setMatrixFilter] = useState<MatrixFilterHandle | null>(null);
  const [yearPending, setYearPending] = useState(false);

  const error =
    matrix.error instanceof ZodError
      ? new Error(t("study.outputs.gems.invalidMatrix"))
      : matrix.error;

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  const retry = (
    <Button color="inherit" disabled={matrix.isFetching} onClick={() => void matrix.refetch()}>
      {t("global.retry")}
    </Button>
  );

  const toolbar = (
    <OutputToolbar
      selectors={<GemsResultSelectors {...selectors} onYearPendingChange={setYearPending} />}
    >
      <OutputColumnSearch
        label={t("study.outputs.gems.searchMetrics")}
        tooltip={t("study.outputs.gems.searchMetricsHint")}
        {...filters.searchProps}
      />
      {filters.availableStatistics.length > 0 && (
        <OutputStatisticsFilter
          value={filters.selectedStatistics}
          options={filters.availableStatistics}
          onChange={filters.handleStatisticsChange}
        />
      )}
      {(matrix.isPending || !!matrix.data?.columns.length) && (
        <MatrixFilterButton
          active={matrixFilter?.active}
          onClick={matrixFilter?.toggleFilter}
          disabled={yearPending || !matrixFilter || noMatches}
        />
      )}
    </OutputToolbar>
  );

  if (!grid) {
    return (
      <>
        {toolbar}
        {error ? (
          <ErrorView error={getErrorMessage(error)} primaryActions={retry} />
        ) : (
          <SimpleLoader message="global.loading" />
        )}
      </>
    );
  }

  return (
    <>
      {toolbar}
      <RefetchErrorAlert isRefetchError={matrix.isRefetchError} error={error} action={retry} />
      {/* Keep the drawer's calendar and row selection when a search temporarily matches nothing. */}
      <Box hidden={noMatches} sx={flexContentSx}>
        <GemsResultGrid ref={setMatrixFilter} params={params} grid={grid} />
      </Box>
      {noMatches && (
        <NoMatchingColumns
          title={t("study.outputs.gems.noMatchingMetrics")}
          onReset={filters.resetFilters}
        />
      )}
    </>
  );
}

export default GemsResultMatrix;

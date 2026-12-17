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

import DataGridSkeleton from "@/components/DataGridSkeleton";
import FilterableMatrixGrid from "@/components/Matrix/components/FilterableMatrixGrid";
import { MIN_AUTO_COL_WIDTH } from "@/components/Matrix/shared/constants";
import { isNonEmptyMatrix, type ResultMatrixDTO } from "@/components/Matrix/shared/types";
import {
  computeColumnWidths,
  generateDateTime,
  generateResultColumns,
  groupResultColumns,
} from "@/components/Matrix/shared/utils";
import EmptyView from "@/components/page/EmptyView";
import UsePromiseCond, { mergeResponses } from "@/components/utils/UsePromiseCond";
import usePromise from "@/hooks/usePromise";
import useThemeColorScheme from "@/hooks/useThemeColorScheme";
import { getStudyMatrixIndex } from "@/services/api/matrix";
import { getStudyData } from "@/services/api/study";
import type { MatrixIndex } from "@/types/types";
import { sanitizeJsonResponse } from "@/utils/apiUtils";
import { toError } from "@/utils/fnUtils";
import { isSearchMatching } from "@/utils/stringUtils";
import GridOffIcon from "@mui/icons-material/GridOff";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useUnmount } from "react-use";
import useOutputContext from "../../-hooks/useOutputContext";
import { createOutputDataPath, isLink } from "../../-utils";
import NoMatchingColumns from "../NoMatchingColumns";
import { getSearchTerms } from "../utils";
import { DATE_GRID_COLUMN, DEFAULT_COLUMNS_FILTERS, hasColumnStatistics } from "./utils";

function OutputMatrix() {
  const { t } = useTranslation();
  const { isDarkMode } = useThemeColorScheme();

  const {
    studyId,
    output,
    item,
    dataType,
    frequency,
    year,
    monteCarloMode,
    columnsFilters,
    setColumnsFilters,
    setIsMatrixDataLoaded,
    matrixFilterRef,
  } = useOutputContext();

  const path = createOutputDataPath({
    output,
    item,
    dataType,
    frequency,
    year,
  });

  const matrixResultResponse = usePromise(
    async () => {
      const data = await getStudyData<ResultMatrixDTO | string>(studyId, path);

      return sanitizeJsonResponse<ResultMatrixDTO>(data);
    },
    {
      onDataChange: (data) => {
        setIsMatrixDataLoaded(!!data && isNonEmptyMatrix(data.data));
      },
      resetDataOnReload: true,
      resetErrorOnReload: true,
      deps: [studyId, path],
    },
  );

  const matrixIndexResponse = usePromise<MatrixIndex | undefined>(
    () => getStudyMatrixIndex(studyId, path),
    {
      resetDataOnReload: true,
      resetErrorOnReload: true,
      deps: [studyId, path],
    },
  );

  useUnmount(() => {
    setIsMatrixDataLoaded(false);
  });

  const gridColumns = useMemo(() => {
    if (!matrixResultResponse.data || matrixResultResponse.data.columns.length === 0) {
      return [];
    }

    const { columns, data } = matrixResultResponse.data;
    const results = groupResultColumns(generateResultColumns({ titles: columns }), isDarkMode);

    // Hiding statistics can give the remaining columns a fixed group-header
    // width. Glide then skips numeric auto-sizing and clips large amounts.
    // Measure its usual sample once per layout, never all rows on each search.
    const sample = data.length <= 10 ? data : [...data.slice(0, 9), data[data.length - 1]];
    const widths = computeColumnWidths(sample, results, (cell) =>
      results[cell[0]].group ? cell : null,
    );

    for (const column of results) {
      const width = widths.get(column.id) ?? 0;

      if (width > (column.width ?? MIN_AUTO_COL_WIDTH)) {
        column.width = width;
      }
    }

    results.unshift(DATE_GRID_COLUMN);

    return results;
  }, [matrixResultResponse.data, isDarkMode]);

  const filteredGridColumns = useMemo(() => {
    const { searches, inputSearch, stats } = columnsFilters;
    const terms = getSearchTerms(searches, inputSearch);
    const hasStats = hasColumnStatistics(monteCarloMode);

    return gridColumns.map((column) => {
      const { id, group, title } = column;

      if (id === DATE_GRID_COLUMN.id) {
        return column;
      }

      const matchesSearch = terms.length === 0 || isSearchMatching(terms, group || title);
      const matchesStatistic = !group || !hasStats || stats.some((stat) => stat === title);

      return matchesSearch && matchesStatistic ? column : { ...column, hidden: true };
    });
  }, [columnsFilters, gridColumns, monteCarloMode]);

  const dateTime = useMemo(
    () => matrixIndexResponse.data && generateDateTime(matrixIndexResponse.data),
    [matrixIndexResponse.data],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <UsePromiseCond
      response={mergeResponses(matrixResultResponse, matrixIndexResponse)}
      ifPending={() => <DataGridSkeleton />}
      ifFulfilled={([matrixResult, matrixIndex]) => {
        if (!matrixResult.columns.length || !isNonEmptyMatrix(matrixResult.data)) {
          return <EmptyView title={t("global.noData")} icon={GridOffIcon} />;
        }

        if (!filteredGridColumns.some(({ id, hidden }) => id !== DATE_GRID_COLUMN.id && !hidden)) {
          return (
            <NoMatchingColumns
              title={t("study.outputs.noMatchingVariables")}
              onReset={() => setColumnsFilters(DEFAULT_COLUMNS_FILTERS)}
            />
          );
        }

        return (
          <FilterableMatrixGrid
            ref={matrixFilterRef}
            filterPersistence={{
              studyId,
              key: JSON.stringify([
                "outputs",
                output.id,
                isLink(item) ? "links" : "areas",
                year > 0 ? "mc-ind" : "mc-all",
                dataType,
              ]),
            }}
            data={matrixResult.data}
            rows={matrixResult.data.length}
            columns={filteredGridColumns}
            dateTime={dateTime}
            timeFrequency={matrixIndex.level}
            readOnly
          />
        );
      }}
      ifRejected={(err) => (
        <EmptyView
          title={
            // 404 error is expected when there is no data
            // for the selected area or link result
            // TODO: Instead this should be an empty response from the server
            toError(err).message.includes("404") ? t("global.noData") : t("data.error.matrix")
          }
          icon={GridOffIcon}
        />
      )}
    />
  );
}

export default OutputMatrix;

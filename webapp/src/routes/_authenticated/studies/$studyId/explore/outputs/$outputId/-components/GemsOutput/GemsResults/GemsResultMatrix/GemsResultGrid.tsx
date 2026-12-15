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
import EmptyView from "@/components/page/EmptyView";
import type { GemsViewMatrixParams } from "@/services/api/studies/outputs/gemsViews/types";
import GridOffIcon from "@mui/icons-material/GridOff";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import NoMatchingColumns from "../../../NoMatchingColumns";
import type { ResultGrid } from "./adapter";

interface Props {
  ref: React.Ref<MatrixFilterHandle>;
  params: GemsViewMatrixParams;
  grid: ResultGrid;
  onResetFilters: VoidFunction;
}

function GemsResultGrid({
  ref,
  params: { studyId, outputId, viewId, mcYear },
  grid: { data, index, sourceColumns, columns, calendar },
  onResetFilters,
}: Props) {
  const { t } = useTranslation();

  // Share time filters across locations and individual years. Statistics across
  // scenarios use a separate scope. Column positions require the same layout.
  const isScenarioSummary = mcYear === undefined;
  const rowKey = JSON.stringify(["gems", outputId, viewId, isScenarioSummary]);
  const key = useMemo(
    () => JSON.stringify([rowKey, index, sourceColumns]),
    [rowKey, index, sourceColumns],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (!index.steps) {
    return <EmptyView title={t("global.noData")} icon={GridOffIcon} />;
  }

  if (!isNonEmptyMatrix(data)) {
    return (
      <NoMatchingColumns
        title={t("study.outputs.gems.noMatchingMetrics")}
        onReset={onResetFilters}
      />
    );
  }

  return (
    <FilterableMatrixGrid
      key={key}
      ref={ref}
      filterPersistence={{ studyId, key, rowKey: calendar ? rowKey : undefined }}
      columns={columns}
      data={data}
      rows={data.length}
      rowHeaders={calendar?.rowHeaders}
      rowDates={calendar?.dates}
      timeFrequency={calendar?.level}
      readOnly
    />
  );
}

export default GemsResultGrid;

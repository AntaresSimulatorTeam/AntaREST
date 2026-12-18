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
import type { ResultGrid } from "./adapter";

interface Props {
  ref: React.Ref<MatrixFilterHandle>;
  params: GemsViewMatrixParams;
  grid: ResultGrid;
}

function GemsResultGrid({
  ref,
  params: { studyId, outputId, viewId, mcYear },
  grid: { data, index, sourceColumns, columnIndices, columns, calendar },
}: Props) {
  const { t } = useTranslation();

  // Share time filters across locations and individual years. Statistics across
  // scenarios use a separate scope. Column positions require the same layout.
  const isScenarioSummary = mcYear === undefined;
  const rowKey = JSON.stringify(["gems", outputId, viewId, isScenarioSummary]);

  // Remount only when the source layout changes. The drawer remembers positions
  // within the visible subset, so its storage key also follows toolbar filters.
  const gridKey = useMemo(
    () => JSON.stringify([rowKey, index, sourceColumns]),
    [rowKey, index, sourceColumns],
  );
  const filterKey = useMemo(
    () =>
      columnIndices
        ? JSON.stringify([rowKey, index, columnIndices.map((i) => sourceColumns[i])])
        : gridKey,
    [columnIndices, rowKey, index, sourceColumns, gridKey],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (!index.steps || !isNonEmptyMatrix(data)) {
    return <EmptyView title={t("global.noData")} icon={GridOffIcon} />;
  }

  // TODO: Derive GEMS temporal range defaults from the calendar. A three-row
  // series starting in March with a two-hour step can lose every result when
  // the drawer compares hours of the year against its default range of 1–3.
  return (
    <FilterableMatrixGrid
      key={gridKey}
      ref={ref}
      filterPersistence={{ studyId, key: filterKey, rowKey: calendar ? rowKey : undefined }}
      sourceColumnIndices={columnIndices}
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

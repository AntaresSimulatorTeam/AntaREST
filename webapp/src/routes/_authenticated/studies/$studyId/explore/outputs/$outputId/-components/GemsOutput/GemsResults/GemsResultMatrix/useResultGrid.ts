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

import useThemeColorScheme from "@/hooks/useThemeColorScheme";
import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { lruMemoize } from "@reduxjs/toolkit";
import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { shallowEqual } from "react-redux";
import { getMatchingColumnIndices, getResultGrid, prepareResultMatrix } from "./adapter";
import { getResultCalendar } from "./calendar";

function useResultGrid(
  matrix: GemsViewMatrix | undefined,
  searches: string[],
  selectedStats?: string[],
) {
  const { t } = useTranslation();
  const { isDarkMode } = useThemeColorScheme();
  const prepared = useMemo(() => matrix && prepareResultMatrix(matrix), [matrix]);

  // A language change updates the row labels even when the column title stays "Date".
  const index = matrix?.index;
  const calendar = useMemo(() => index && getResultCalendar(index, t("global.date")), [index, t]);
  const grid = useMemo(
    () => prepared && getResultGrid(prepared, isDarkMode, calendar),
    [prepared, isDarkMode, calendar],
  );

  // Keep the grid columns stable while typing a search that matches the same metrics.
  const selectColumns = useMemo(
    () => lruMemoize(getMatchingColumnIndices, { resultEqualityCheck: shallowEqual }),
    [],
  );

  if (!grid) {
    return;
  }

  const columnIndices = selectColumns(grid.sourceColumns, searches, selectedStats);

  return columnIndices.length === grid.sourceColumns.length ? grid : { ...grid, columnIndices };
}

export default useResultGrid;

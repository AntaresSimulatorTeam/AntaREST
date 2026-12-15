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

function useResultGrid(
  matrix: GemsViewMatrix | undefined,
  searches: string[],
  selectedStats?: string[],
) {
  const { t } = useTranslation();
  const { isDarkMode } = useThemeColorScheme();
  const dateTitle = t("global.date");
  const prepared = useMemo(() => matrix && prepareResultMatrix(matrix), [matrix]);

  // Keep the same indices while a search matches the same columns, avoiding a copy of every row.
  const selectColumns = useMemo(
    () => lruMemoize(getMatchingColumnIndices, { resultEqualityCheck: shallowEqual }),
    [],
  );
  const matchingColumnIndices = matrix && selectColumns(matrix.columns, searches, selectedStats);

  return useMemo(() => {
    if (prepared && matchingColumnIndices) {
      return getResultGrid(prepared, matchingColumnIndices, isDarkMode, dateTitle);
    }
  }, [prepared, matchingColumnIndices, isDarkMode, dateTitle]);
}

export default useResultGrid;

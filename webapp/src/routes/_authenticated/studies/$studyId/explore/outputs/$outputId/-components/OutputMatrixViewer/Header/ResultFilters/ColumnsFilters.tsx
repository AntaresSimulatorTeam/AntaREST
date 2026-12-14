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

import { useTranslation } from "react-i18next";
import useOutputContext from "../../../../-hooks/useOutputContext";
import OutputColumnSearch from "../../../OutputColumnSearch";
import OutputStatisticsFilter from "../../../OutputStatisticsFilter";
import { COLUMN_STATISTICS, isMonteCarloModeHasStats } from "../../utils";

function ColumnsFilters() {
  const { t } = useTranslation();
  const { monteCarloMode, setColumnsFilters, columnsFilters } = useOutputContext();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <OutputColumnSearch
        label={t("study.outputs.searchVariables")}
        tooltip={t("study.outputs.searchVariablesHint")}
        value={columnsFilters.searches}
        inputValue={columnsFilters.inputSearch}
        onSearchValuesChange={(searches) => setColumnsFilters((prev) => ({ ...prev, searches }))}
        onInputValueChange={(inputSearch) =>
          setColumnsFilters((prev) => ({ ...prev, inputSearch }))
        }
      />
      {isMonteCarloModeHasStats(monteCarloMode) && (
        <OutputStatisticsFilter
          value={columnsFilters.stats}
          options={COLUMN_STATISTICS}
          onChange={(stats) => setColumnsFilters((prev) => ({ ...prev, stats }))}
        />
      )}
    </>
  );
}

export default ColumnsFilters;

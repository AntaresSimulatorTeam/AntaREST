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

import DownloadMatrixButton from "@/components/buttons/DownloadMatrixButton";
import FilterListIcon from "@mui/icons-material/FilterList";
import { IconButton, Tooltip } from "@mui/material";
import { useTranslation } from "react-i18next";
import useOutputContext from "../../../-hooks/useOutputContext";
import { createOutputDataPath } from "../../../-utils";
import OutputToolbar from "../../OutputToolbar";
import { buildVariableViewParams } from "../utils";
import DownloadVariableViewButton from "./DownloadVariableViewButton";
import ResultFilters from "./ResultFilters";
import ColumnsFilters from "./ResultFilters/ColumnsFilters";
import VariablesFilters from "./ResultFilters/VariablesFilters";

function Header() {
  const { t } = useTranslation();
  const {
    studyId,
    output,
    item,
    monteCarloMode,
    dataType,
    frequency,
    year,
    clusterId,
    variable,
    isMatrixDataLoaded,
    matrixFilter,
  } = useOutputContext();

  const isVariablePerVariable = monteCarloMode === "variable-per-variable";

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <OutputToolbar
      selectors={
        <>
          <ResultFilters />
          {isVariablePerVariable && <VariablesFilters />}
        </>
      }
    >
      {!isVariablePerVariable && <ColumnsFilters />}
      <Tooltip title={matrixFilter ? t("matrix.filter.filterData") : ""}>
        <IconButton
          aria-label={t("matrix.filter.filterData")}
          onClick={matrixFilter?.toggleFilter}
          disabled={!matrixFilter}
          sx={{ width: 32, height: 32 }}
        >
          <FilterListIcon />
        </IconButton>
      </Tooltip>
      {isVariablePerVariable ? (
        <DownloadVariableViewButton
          params={buildVariableViewParams({ item, dataType, frequency, clusterId, variable })}
          disabled={!isMatrixDataLoaded}
        />
      ) : (
        <DownloadMatrixButton
          studyId={studyId}
          path={createOutputDataPath({
            output,
            item,
            dataType,
            frequency,
            year,
          })}
          disabled={!isMatrixDataLoaded}
        />
      )}
    </OutputToolbar>
  );
}

export default Header;

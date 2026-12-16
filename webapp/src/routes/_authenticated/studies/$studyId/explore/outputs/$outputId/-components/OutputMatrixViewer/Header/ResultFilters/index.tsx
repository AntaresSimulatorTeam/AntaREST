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

import SelectFE from "@/components/fieldEditors/SelectFE";
import { useEffect, useMemo } from "react";
import { useTranslation } from "react-i18next";
import useOutputContext from "../../../../-hooks/useOutputContext";
import MonteCarloYearField from "../../../MonteCarloYearField";
import { outputSelectSlots } from "../../../styles";
import { resultFilterStyles } from "../styles";
import { FREQUENCY_OPTIONS, getDataTypeOptions, MONTE_CARLO_MODE_OPTIONS } from "./utils";

function ResultFilters() {
  const { t } = useTranslation();
  const {
    output,
    item,
    monteCarloMode,
    setMonteCarloMode,
    year,
    setYear,
    dataType,
    setDataType,
    frequency,
    setFrequency,
  } = useOutputContext();

  const dataTypeOptions = useMemo(
    () => getDataTypeOptions(item, monteCarloMode),
    [item, monteCarloMode],
  );

  // Update dataType when options change if the current dataType is not in the new options
  useEffect(() => {
    if (!dataTypeOptions.some((option) => option.value === dataType)) {
      setDataType(dataTypeOptions[0].value);
    }
  }, [dataTypeOptions, dataType, setDataType]);

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <SelectFE
        label={t("study.outputs.monteCarlo")}
        value={monteCarloMode}
        options={MONTE_CARLO_MODE_OPTIONS}
        size="extra-small"
        slotProps={outputSelectSlots}
        sx={resultFilterStyles.monteCarlo}
        onChange={({ target }) => {
          // Reset the year with the mode so the matrix and download paths stay in sync.
          setMonteCarloMode(target.value);
          setYear(target.value === "mc-ind" ? 1 : -1);
        }}
      />
      <SelectFE
        label={t("study.outputs.display")}
        value={dataType}
        options={dataTypeOptions}
        size="extra-small"
        slotProps={outputSelectSlots}
        sx={resultFilterStyles.display}
        onChange={(event) => setDataType(event.target.value)}
      />
      <SelectFE
        label={t("study.outputs.temporality")}
        value={frequency}
        options={FREQUENCY_OPTIONS}
        size="extra-small"
        onChange={(event) => setFrequency(event.target.value)}
        slotProps={outputSelectSlots}
        sx={resultFilterStyles.temporality}
      />
      {monteCarloMode === "mc-ind" && (
        <MonteCarloYearField
          label={t("global.year")}
          year={year}
          nbYears={output.nbYears}
          onChange={setYear}
          sx={resultFilterStyles.year}
        />
      )}
    </>
  );
}

export default ResultFilters;

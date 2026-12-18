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
import { useTranslation } from "react-i18next";
import MonteCarloYearField from "../../MonteCarloYearField";
import { outputSelectSlots } from "../../styles";
import { resultSelectorStyles } from "./styles";
import type useResultSelection from "./useResultSelection";

export interface GemsResultSelectorProps
  extends Pick<ReturnType<typeof useResultSelection>, "selection" | "options" | "select"> {
  nbYears: number;
  onYearPendingChange?: (pending: boolean) => void;
}

function GemsResultSelectors({
  selection: { category, view, location, aggregation, mcYear },
  options: { viewIds, aggregations },
  select,
  nbYears,
  onYearPendingChange,
}: GemsResultSelectorProps) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <SelectFE
        label={t("study.outputs.gems.view")}
        options={viewIds}
        value={view ?? ""}
        disabled={view === undefined}
        onChange={({ target }) => select({ view: target.value })}
        size="extra-small"
        slotProps={outputSelectSlots}
        sx={resultSelectorStyles.view}
      />
      <SelectFE
        label={t("study.outputs.gems.aggregation")}
        options={aggregations}
        value={aggregation ?? ""}
        disabled={aggregation === undefined}
        onChange={({ target }) => select({ aggregation: target.value })}
        size="extra-small"
        slotProps={outputSelectSlots}
        sx={resultSelectorStyles.aggregation}
      />
      {mcYear !== undefined && (
        <MonteCarloYearField
          // A different result discards the draft. Changing only the year must keep focus.
          key={JSON.stringify([category, view, location, aggregation])}
          label={t("study.outputs.gems.mcYear")}
          year={mcYear}
          nbYears={nbYears}
          onChange={(mcYear) => select({ mcYear })}
          onPendingChange={onYearPendingChange}
          sx={resultSelectorStyles.year}
        />
      )}
    </>
  );
}

export default GemsResultSelectors;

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
import { outputSelectSlots } from "../../styles";
import MonteCarloYearField from "./MonteCarloYearField";
import type useResultSelection from "./useResultSelection";

interface Props
  extends Pick<ReturnType<typeof useResultSelection>, "selection" | "options" | "select"> {
  nbYears: number;
}

function GemsResultSelectors({
  selection: { view, location, aggregation, mcYear },
  options: { viewIds, aggregations },
  select,
  nbYears,
}: Props) {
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
        sx={{ minWidth: 112, maxWidth: "min(360px, 100%)" }}
      />
      <SelectFE
        label={t("study.outputs.gems.aggregation")}
        options={aggregations}
        value={aggregation ?? ""}
        disabled={aggregation === undefined}
        onChange={({ target }) => select({ aggregation: target.value })}
        size="extra-small"
        slotProps={outputSelectSlots}
        sx={{ minWidth: "min(140px, 100%)", maxWidth: "min(360px, 100%)" }}
      />
      {mcYear !== undefined && (
        <MonteCarloYearField
          key={JSON.stringify([view, location, aggregation, mcYear])}
          year={mcYear}
          nbYears={nbYears}
          onChange={(mcYear) => select({ mcYear })}
        />
      )}
    </>
  );
}

export default GemsResultSelectors;

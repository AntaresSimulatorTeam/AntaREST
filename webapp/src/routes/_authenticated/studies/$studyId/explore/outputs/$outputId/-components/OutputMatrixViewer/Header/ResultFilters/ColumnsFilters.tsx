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

import SearchMultipleFE from "@/components/fieldEditors/SearchMultipleFE";
import { Stack } from "@mui/material";
import { useState } from "react";
import { useUpdateEffect } from "react-use";
import useOutputContext from "../../../../-hooks/useOutputContext";
import OutputStatisticsFilter from "../../../OutputStatisticsFilter";
import { COLUMN_STATISTICS, isMonteCarloModeHasStats, type ColumnStatistics } from "../../utils";

function ColumnsFilters() {
  const { monteCarloMode, setColumnsFilters, columnsFilters } = useOutputContext();
  const [searches, setSearches] = useState(columnsFilters.searches);
  const [inputSearch, setInputSearch] = useState("");
  const stats = COLUMN_STATISTICS.filter((stat) => columnsFilters.stats[stat]);
  const isStatsEnabled = isMonteCarloModeHasStats(monteCarloMode);

  // Update columns filters when a search changes
  useUpdateEffect(() => {
    setColumnsFilters((prev) => ({
      ...prev,
      searches: inputSearch ? [...searches, inputSearch] : searches,
    }));
  }, [inputSearch, searches, setColumnsFilters]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleStatsChange(selectedStats: ColumnStatistics[]) {
    const newStats = { ...columnsFilters.stats };

    for (const stat of COLUMN_STATISTICS) {
      newStats[stat] = selectedStats.includes(stat);
    }

    setColumnsFilters((prev) => ({ ...prev, stats: newStats }));
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Stack spacing={1} sx={{ flexShrink: 0 }}>
      <SearchMultipleFE
        value={searches}
        inputValue={inputSearch}
        onSearchValuesChange={setSearches}
        onInputValueChange={setInputSearch}
        size="extra-small"
        sx={{ minWidth: 120 }}
      />
      {isStatsEnabled && (
        <OutputStatisticsFilter
          value={stats}
          options={COLUMN_STATISTICS}
          onChange={handleStatsChange}
        />
      )}
    </Stack>
  );
}

export default ColumnsFilters;

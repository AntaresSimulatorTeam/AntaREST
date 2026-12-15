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

import type { GemsViewMatrix } from "@/services/api/studies/outputs/gemsViews/types";
import { useMemo, useState } from "react";
import { getSearchTerms } from "../../../searchUtils";

function useResultFilters(columns: GemsViewMatrix["columns"] | undefined) {
  const [searches, setSearches] = useState<string[]>([]);
  const [inputSearch, setInputSearch] = useState("");
  // Undefined follows all available statistics. An empty array explicitly selects none.
  const [statistics, setStatistics] = useState<string[]>();

  const searchTerms = useMemo(() => getSearchTerms(searches, inputSearch), [searches, inputSearch]);
  const availableStatistics = useMemo(
    () => [...new Set(columns?.map(([, , stat]) => stat).filter(Boolean))],
    [columns],
  );
  const selectedStatistics = useMemo(() => {
    if (!statistics) {
      return availableStatistics;
    }

    if (!statistics.length) {
      return statistics;
    }

    // A previous view's selection may not apply to this view.
    const matching = availableStatistics.filter((stat) => statistics.includes(stat));

    return matching.length ? matching : availableStatistics;
  }, [availableStatistics, statistics]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleStatisticsChange(value: string[]) {
    setStatistics(value.length === availableStatistics.length ? undefined : value);
  }

  function resetFilters() {
    setSearches([]);
    setInputSearch("");
    setStatistics(undefined);
  }

  return {
    searchTerms,
    searchProps: {
      value: searches,
      inputValue: inputSearch,
      onSearchValuesChange: setSearches,
      onInputValueChange: setInputSearch,
    },
    availableStatistics,
    selectedStatistics,
    handleStatisticsChange,
    resetFilters,
  };
}

export default useResultFilters;

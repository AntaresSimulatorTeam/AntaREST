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

import CustomScrollbar from "@/components/CustomScrollbar";
import SelectFE from "@/components/fieldEditors/SelectFE";
import type { MatrixFilterHandle } from "@/components/Matrix/components/MatrixFilter/types";
import EmptyView from "@/components/page/EmptyView";
import type { GemsViews } from "@/services/api/studies/outputs/gemsViews/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import FilterListIcon from "@mui/icons-material/FilterList";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Box, IconButton, Stack, Tooltip } from "@mui/material";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import OutputCategorySelect from "../../OutputCategorySelect";
import OutputResultsLayout from "../../OutputResultsLayout";
import { outputSelectSlots } from "../../outputSelectStyles";
import GemsResultMatrix from "./GemsResultMatrix";
import MonteCarloYearField from "./MonteCarloYearField";
import useResultSelection from "./useResultSelection";

interface Props extends OutputParams {
  nbYears: number;
  views: GemsViews;
}

function GemsResults({ studyId, outputId, views, nbYears }: Props) {
  const { t } = useTranslation();
  const { selection, options, pattern, select } = useResultSelection(views, nbYears);
  const { category, view, location, aggregation, mcYear } = selection;
  const [filter, setFilter] = useState<MatrixFilterHandle | null>(null);

  if (views.length === 0) {
    return <EmptyView title={t("study.outputs.gems.noViews")} icon={GridOffIcon} />;
  }

  function renderResult() {
    if (category === undefined || view === undefined) {
      return <EmptyView title={t("study.outputs.gems.noCategoryViews")} />;
    }

    // Locations are read from files for each aggregation pattern, so a view without patterns has neither.
    if (!pattern) {
      return <EmptyView title={t("study.outputs.gems.noAggregations")} />;
    }

    if (location === undefined) {
      return <EmptyView title={t("study.outputs.gems.noLocations")} />;
    }

    if (!pattern.scenario && mcYear === undefined) {
      return <EmptyView title={t("global.noData")} />;
    }

    return (
      <GemsResultMatrix
        ref={setFilter}
        studyId={studyId}
        outputId={outputId}
        viewId={view}
        metricLocation={location}
        timeGranularity={pattern.timeGranularity}
        mcYear={mcYear}
      />
    );
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <OutputResultsLayout
      splitId="gems-results"
      category={
        category !== undefined && (
          <OutputCategorySelect
            options={options.categories}
            value={category}
            onChange={(category) => select({ category })}
          />
        )
      }
      navigationLabel={t("study.outputs.gems.locations")}
      listKey={JSON.stringify([category, view])}
      list={options.locations.map((id) => ({ id, label: id }))}
      value={location}
      onSelect={(location) => select({ location })}
    >
      <Stack alignItems="center" spacing={1}>
        <CustomScrollbar style={{ flex: 1, minWidth: 0 }}>
          <Stack spacing={1} sx={{ pt: 1, width: "max-content" }}>
            <SelectFE
              label={t("study.outputs.gems.view")}
              options={options.viewIds}
              value={view ?? ""}
              disabled={view === undefined}
              onChange={({ target }) => select({ view: target.value })}
              size="extra-small"
              slotProps={outputSelectSlots}
              sx={{ minWidth: 128, maxWidth: "min(360px, 75vw)" }}
            />
            <SelectFE
              label={t("study.outputs.gems.aggregation")}
              options={options.aggregations}
              value={aggregation ?? ""}
              disabled={aggregation === undefined}
              onChange={({ target }) => select({ aggregation: target.value })}
              size="extra-small"
              slotProps={outputSelectSlots}
              sx={{ minWidth: 150, maxWidth: "min(360px, 75vw)" }}
            />
            {mcYear !== undefined && (
              <MonteCarloYearField
                key={mcYear}
                year={mcYear}
                nbYears={nbYears}
                onChange={(mcYear) => select({ mcYear })}
              />
            )}
          </Stack>
        </CustomScrollbar>
        {filter && (
          <Tooltip title={t("matrix.filter.filterData")}>
            <IconButton aria-label={t("matrix.filter.filterData")} onClick={filter.toggleFilter}>
              <FilterListIcon />
            </IconButton>
          </Tooltip>
        )}
      </Stack>
      <Box sx={{ flex: 1, minHeight: 0 }}>{renderResult()}</Box>
    </OutputResultsLayout>
  );
}

export default GemsResults;

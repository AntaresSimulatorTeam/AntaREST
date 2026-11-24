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
import EmptyView from "@/components/page/EmptyView";
import ViewWrapper from "@/components/page/ViewWrapper";
import type { GemsViews } from "@/services/api/studies/outputs/gemsViews/types";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Box, Stack } from "@mui/material";
import { useTranslation } from "react-i18next";
import OutputCategorySelect from "../../OutputCategorySelect";
import OutputResultsLayout from "../../OutputResultsLayout";
import GemsResultMatrix from "./GemsResultMatrix";
import useResultSelection from "./useResultSelection";

interface Props {
  views: GemsViews;
}

function GemsResults({ views }: Props) {
  const { t } = useTranslation();
  const { selection, options, select } = useResultSelection(views);
  const { category, view, location, aggregation } = selection;

  if (views.length === 0) {
    return <EmptyView title={t("study.outputs.gems.noViews")} icon={GridOffIcon} />;
  }

  function renderResult() {
    if (category === undefined || view === undefined) {
      return <EmptyView title={t("study.outputs.gems.noCategoryViews")} />;
    }

    // Locations are read from files for each aggregation pattern, so a view without patterns has neither.
    if (aggregation === undefined) {
      return <EmptyView title={t("study.outputs.gems.noAggregations")} />;
    }

    if (location === undefined) {
      return <EmptyView title={t("study.outputs.gems.noLocations")} />;
    }

    return (
      <GemsResultMatrix
        taxonomy={category}
        viewId={view}
        locationId={location}
        aggregationPatternId={aggregation}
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
      <ViewWrapper flex={{ gap: 1.5 }}>
        <CustomScrollbar>
          <Stack spacing={1} sx={{ pt: 1, width: "max-content" }}>
            <SelectFE
              label={t("study.outputs.gems.view")}
              options={options.viewIds}
              value={view ?? ""}
              disabled={view === undefined}
              onChange={({ target }) => select({ view: target.value })}
              size="extra-small"
              sx={{ minWidth: 150 }}
            />
            <SelectFE
              label={t("study.outputs.gems.aggregation")}
              options={options.aggregations}
              value={aggregation ?? ""}
              disabled={aggregation === undefined}
              onChange={({ target }) => select({ aggregation: target.value })}
              size="extra-small"
              sx={{ minWidth: 150 }}
            />
          </Stack>
        </CustomScrollbar>
        <Box sx={{ flex: 1, minHeight: 0 }}>{renderResult()}</Box>
      </ViewWrapper>
    </OutputResultsLayout>
  );
}

export default GemsResults;

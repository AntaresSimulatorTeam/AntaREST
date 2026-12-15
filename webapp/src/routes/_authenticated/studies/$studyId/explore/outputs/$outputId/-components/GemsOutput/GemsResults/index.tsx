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

import EmptyView from "@/components/page/EmptyView";
import type { GemsViews } from "@/services/api/studies/outputs/gemsViews/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import GridOffIcon from "@mui/icons-material/GridOff";
import { useTranslation } from "react-i18next";
import OutputCategorySelect from "../../OutputCategorySelect";
import OutputResultsLayout from "../../OutputResultsLayout";
import OutputToolbar from "../../OutputToolbar";
import GemsResultMatrix from "./GemsResultMatrix";
import GemsResultSelectors from "./GemsResultSelectors";
import useResultSelection from "./useResultSelection";

const emptyMessages = {
  "no-category-views": "study.outputs.gems.noCategoryViews",
  "no-aggregations": "study.outputs.gems.noAggregations",
  "no-locations": "study.outputs.gems.noLocations",
  "no-years": "global.noData",
} as const;

interface Props extends OutputParams {
  nbYears: number;
  views: GemsViews;
}

function GemsResults({ studyId, outputId, views, nbYears }: Props) {
  const { t } = useTranslation();
  const { selection, options, result, select } = useResultSelection(views, nbYears);
  const { category, view, location } = selection;

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (result.status === "no-views") {
    return <EmptyView title={t("study.outputs.gems.noViews")} icon={GridOffIcon} />;
  }

  const selectors = (
    <GemsResultSelectors
      selection={selection}
      options={options}
      select={select}
      nbYears={nbYears}
    />
  );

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
      searchPlaceholder={t("study.outputs.gems.searchLocations")}
      listKey={JSON.stringify([category, view])}
      list={options.locations.map((id) => ({ id, label: id }))}
      value={location}
      onSelect={(location) => select({ location })}
    >
      {result.status === "ready" ? (
        <GemsResultMatrix params={{ studyId, outputId, ...result.params }} selectors={selectors} />
      ) : (
        <>
          <OutputToolbar selectors={selectors} />
          <EmptyView title={t(emptyMessages[result.status])} />
        </>
      )}
    </OutputResultsLayout>
  );
}

export default GemsResults;

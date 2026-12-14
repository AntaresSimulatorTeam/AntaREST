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

import ErrorView from "@/components/page/ErrorView";
import UsePromiseCond from "@/components/utils/UsePromiseCond";
import useAppSelector from "@/redux/hooks/useAppSelector";
import useStudySynthesis from "@/redux/hooks/useStudySynthesis";
import { getAreas, getDistricts, getLinks } from "@/redux/selectors";
import { getErrorMessage } from "@/utils/apiUtils";
import AutoAwesomeMotionIcon from "@mui/icons-material/AutoAwesomeMotion";
import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { isDistrict, SYNTHESIS_ITEMS, type LegacyOutputProps, type ListType } from "../-utils";
import OutputCategorySelect from "./OutputCategorySelect";
import OutputMatrixViewer from "./OutputMatrixViewer";
import OutputResultsLayout from "./OutputResultsLayout";
import SynthesisViewer from "./SynthesisViewer";

function LegacyOutput({ studyId, output }: LegacyOutputProps) {
  const { t } = useTranslation();
  const [listType, setListType] = useState<ListType>("areas");
  const [selectedId, setSelectedId] = useState<string>();
  const categories: ListType[] = output.synthesis
    ? ["areas", "links", "synthesis"]
    : ["areas", "links"];

  const synthesis = useStudySynthesis({ studyId });
  const areas = useAppSelector((state) => getAreas(state, studyId));
  const districts = useAppSelector((state) => getDistricts(state, studyId));
  const links = useAppSelector((state) => getLinks(state, studyId));

  const list = useMemo(() => {
    if (listType === "areas") {
      const adaptedDistricts = districts.map((district) => ({
        ...district,
        // In the `output` folder of the studies, district and area folders share the same
        // hierarchy level. Area folders are named using their IDs, whereas district folders
        // are named using the `@ ` prefix followed by their IDs.
        id: `@ ${district.id}`,
      }));

      return [...areas, ...adaptedDistricts].map((item) => ({
        id: item.id,
        label: item.name,
        icon: isDistrict(item) ? <AutoAwesomeMotionIcon color="info" /> : undefined,
        data: item,
      }));
    }

    if (listType === "links") {
      return links.map((link) => ({
        id: link.id,
        label: link.label,
        data: link,
      }));
    }

    return SYNTHESIS_ITEMS;
  }, [listType, areas, districts, links]);

  const selectedItem = list.find(({ id }) => id === selectedId) ?? list[0];

  if (!output.synthesis && listType === "synthesis") {
    setListType("areas");
  }

  if (selectedId !== selectedItem?.id) {
    setSelectedId(selectedItem?.id);
  }

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleListTypeChange = (newType: ListType) => {
    setListType(newType);
    setSelectedId(undefined);
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <UsePromiseCond
      response={synthesis}
      ifRejected={(error) => <ErrorView error={getErrorMessage(error)} />}
      ifFulfilled={() => (
        <OutputResultsLayout
          splitId="results"
          category={
            <OutputCategorySelect
              options={categories}
              value={listType}
              getOptionLabel={(category) => t(`study.${category}`)}
              onChange={handleListTypeChange}
            />
          }
          navigationLabel={t(`study.${listType}`)}
          searchPlaceholder={
            listType === "links" ? t("study.outputs.searchLinks") : t("study.outputs.searchAreas")
          }
          list={list}
          value={selectedItem?.id}
          onSelect={setSelectedId}
          disableSearch={listType === "synthesis"}
          multipleSearch
        >
          {selectedItem &&
            (typeof selectedItem.data === "string" ? (
              <SynthesisViewer studyId={studyId} output={output} gridType={selectedItem.data} />
            ) : (
              <OutputMatrixViewer studyId={studyId} output={output} item={selectedItem.data} />
            ))}
        </OutputResultsLayout>
      )}
    />
  );
}

export default LegacyOutput;

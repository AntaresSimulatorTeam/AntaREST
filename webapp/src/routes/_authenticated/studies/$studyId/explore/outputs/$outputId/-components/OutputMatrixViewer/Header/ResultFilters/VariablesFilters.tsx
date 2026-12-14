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

import StringFE from "@/components/fieldEditors/StringFE";
import usePromise from "@/hooks/usePromise";
import { getVariablesList } from "@/services/api/studies/outputs/variableViews";
import { Autocomplete } from "@mui/material";
import { useEffect, useMemo } from "react";
import { useTranslation } from "react-i18next";
import { useUnmount } from "react-use";
import useOutputContext from "../../../../-hooks/useOutputContext";
import { isAreaOrDistrict } from "../../../../-utils";
import { outputAutocompleteSlots } from "../../../styles";
import { isClusterDataType } from "../../utils";
import { getClusters, getVariables } from "./utils";

const autocompleteSx = {
  width: 200,
  maxWidth: 1,
  "& input": { fontSize: "body2.fontSize", height: "auto" },
};

function VariablesFilters() {
  const { t } = useTranslation();
  const { studyId, output, item, dataType, variable, setVariable, clusterId, setClusterId } =
    useOutputContext();
  const showClusterField = isAreaOrDistrict(item) && isClusterDataType(dataType);

  const { data: variablesList } = usePromise(
    () => getVariablesList({ studyId, outputId: output.id }),
    {
      resetDataOnReload: true,
      deps: [studyId, output.id],
    },
  );

  const variableOptions = useMemo(() => {
    if (!variablesList) {
      return [];
    }

    return getVariables({ variablesList, item, dataType, clusterId });
  }, [clusterId, dataType, item, variablesList]);

  const clusterOptions = useMemo(() => {
    if (!variablesList || !showClusterField) {
      return [];
    }

    return getClusters(variablesList, dataType, item.id).map((cluster) => cluster.name);
  }, [variablesList, showClusterField, dataType, item.id]);

  // Select the first option by default if no valid variable is selected
  useEffect(
    () => {
      if (!variable || !variableOptions.includes(variable)) {
        setVariable(variableOptions[0] || "");
      }
    },
    // `variable` is omitted on purpose so the user can clear the field.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [variableOptions, setVariable],
  );

  // Select the first option by default if no valid cluster is selected
  useEffect(
    () => {
      if (!clusterId || !clusterOptions.includes(clusterId)) {
        setClusterId(clusterOptions[0] || "");
      }
    },
    // `clusterId` is omitted on purpose so the user can clear the field.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clusterOptions, setClusterId],
  );

  // Reset variable and clusterId on unmount
  useUnmount(() => {
    setVariable("");
    setClusterId("");
  });

  function getClusterFieldLabel() {
    switch (dataType) {
      case "details":
        return t("study.outputs.thermalCluster");
      case "details-res":
        return t("study.outputs.renewableCluster");
      case "details-STstorage":
        return t("study.outputs.shortTermStorage");
      default:
        return;
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      {showClusterField && (
        <Autocomplete
          options={clusterOptions}
          value={clusterId}
          onChange={(_event, newValue) => {
            setClusterId(newValue || "");
          }}
          disabled={clusterOptions.length === 0}
          noOptionsText={t("study.outputs.noClusters")}
          size="extra-small"
          slotProps={outputAutocompleteSlots}
          sx={autocompleteSx}
          renderInput={(params) => (
            <StringFE {...params} label={getClusterFieldLabel()} size="extra-small" />
          )}
        />
      )}
      <Autocomplete
        options={variableOptions}
        value={variable}
        onChange={(_event, newValue) => {
          setVariable(newValue || "");
        }}
        disabled={variableOptions.length === 0}
        noOptionsText={t("study.outputs.noVariables")}
        size="extra-small"
        slotProps={outputAutocompleteSlots}
        sx={autocompleteSx}
        renderInput={(params) => (
          <StringFE {...params} label={t("study.outputs.variable")} size="extra-small" />
        )}
      />
    </>
  );
}

export default VariablesFilters;

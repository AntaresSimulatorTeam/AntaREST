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
import TableChartOutlinedIcon from "@mui/icons-material/TableChartOutlined";
import { useTranslation } from "react-i18next";

interface Props {
  taxonomy: string;
  viewId: string;
  locationId: string;
  aggregationPatternId: string;
}

// TODO: Load the numerical results for this selection when the matrix API is available.
function GemsResultMatrix({ locationId }: Props) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <EmptyView
      icon={TableChartOutlinedIcon}
      title={t("study.outputs.gems.matrixUnavailable", { location: locationId })}
    />
  );
}

export default GemsResultMatrix;

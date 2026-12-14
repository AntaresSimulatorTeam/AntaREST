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

import RouterButton from "@/components/router/RouterButton";
import type { Output, OutputParams } from "@/services/api/studies/outputs/types";
import FolderOpenOutlinedIcon from "@mui/icons-material/FolderOpenOutlined";
import GridOnOutlinedIcon from "@mui/icons-material/GridOnOutlined";
import { Outlet } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import { outputRoute } from "../../-searchParams";
import OutputWorkspace from "../OutputWorkspace";
import GemsViews from "./GemsViews";

interface Props {
  studyId: OutputParams["studyId"];
  output: Output;
  showFiles: boolean;
}

function GemsOutput({ studyId, output, showFiles }: Props) {
  const { t } = useTranslation();
  const location = outputRoute.useSearch({ select: (search) => search.location });
  const outputName = output.name || output.id;

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <OutputWorkspace
      studyId={studyId}
      outputName={!showFiles && location ? `${outputName} / ${location}` : outputName}
      action={
        <RouterButton
          from="/studies/$studyId/explore/outputs/$outputId"
          to={showFiles ? "." : "./files"}
          search={true}
          activeOptions={{ exact: true }}
          resetScroll={false}
          variant="outlined"
          color={showFiles ? "primary" : "secondary"}
          size="extra-small"
          sx={{ px: 1, py: 0.25, whiteSpace: "nowrap" }}
          startIcon={showFiles ? <GridOnOutlinedIcon /> : <FolderOpenOutlinedIcon />}
        >
          {t(showFiles ? "global.matrix" : "global.files")}
        </RouterButton>
      }
    >
      {/* Keep the pending request and task outcome for this output when leaving Results. */}
      <GemsViews
        studyId={studyId}
        outputId={output.id}
        nbYears={output.nbYears}
        active={!showFiles}
      />
      <Outlet />
    </OutputWorkspace>
  );
}

export default GemsOutput;

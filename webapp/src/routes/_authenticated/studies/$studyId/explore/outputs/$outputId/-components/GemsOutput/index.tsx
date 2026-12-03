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
import type { OutputParams } from "@/services/api/studies/outputs/types";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import FolderOpenOutlinedIcon from "@mui/icons-material/FolderOpenOutlined";
import { Button } from "@mui/material";
import { Activity } from "react";
import { useTranslation } from "react-i18next";
import { outputRoute } from "../../-search";
import OutputWorkspace from "../OutputWorkspace";
import GemsViews from "./GemsViews";

interface Props extends OutputParams {
  outputName: string;
}

function GemsOutput({ studyId, outputId, outputName }: Props) {
  const { t } = useTranslation();
  const showFiles = outputRoute.useSearch({ select: (search) => search.mode === "files" });
  const navigate = outputRoute.useNavigate();

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleToggleFiles() {
    void navigate({
      search: (previous) => ({
        ...previous,
        mode: previous.mode === "files" ? undefined : "files",
      }),
      resetScroll: false,
    });
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <OutputWorkspace
      studyId={studyId}
      outputName={outputName}
      action={
        <Button
          variant="outlined"
          size="extra-small"
          sx={{ px: 1, py: 0.25, whiteSpace: "nowrap" }}
          startIcon={showFiles ? <ArrowBackIcon /> : <FolderOpenOutlinedIcon />}
          onClick={handleToggleFiles}
        >
          {t(showFiles ? "study.outputs.gems.backToResults" : "study.outputs.gems.openFiles")}
        </Button>
      }
    >
      {/* Preserve the search and selection, but let the splitter measure its panes only while visible. */}
      <Activity mode={showFiles ? "hidden" : "visible"}>
        <GemsViews studyId={studyId} outputId={outputId} />
      </Activity>
      {showFiles && (
        // TODO: Mount the output file browser here with studyId and outputId.
        <EmptyView icon={FolderOpenOutlinedIcon} title={t("study.outputs.gems.filesUnavailable")} />
      )}
    </OutputWorkspace>
  );
}

export default GemsOutput;

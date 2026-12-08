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
import FolderOpenOutlinedIcon from "@mui/icons-material/FolderOpenOutlined";
import { createFileRoute } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";

export const Route = createFileRoute(
  "/_authenticated/studies/$studyId/explore/outputs/$outputId/files/",
)({
  component: OutputFiles,
});

function OutputFiles() {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  // TODO: Mount the output file browser here with the study and output IDs from Route.useParams().
  return (
    <EmptyView icon={FolderOpenOutlinedIcon} title={t("study.outputs.gems.filesUnavailable")} />
  );
}

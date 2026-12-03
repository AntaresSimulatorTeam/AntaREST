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

import ViewWrapper from "@/components/page/ViewWrapper";
import RouterButton from "@/components/router/RouterButton";
import type { Study } from "@/services/api/studies/types";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import { Box, Divider, Stack, Typography } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props {
  studyId: Study["id"];
  outputName: string;
  action?: React.ReactNode;
  children: React.ReactNode;
}

function OutputWorkspace({ studyId, outputName, action, children }: Props) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <ViewWrapper flex disablePadding>
      <Stack
        component="header"
        spacing={1}
        sx={{
          px: 1,
          height: 36,
          flexShrink: 0,
          bgcolor: "background.paper",
          borderBottom: 1,
          borderColor: "divider",
        }}
      >
        <RouterButton
          to="/studies/$studyId/explore/outputs"
          params={{ studyId }}
          activeOptions={{ exact: true }}
          size="extra-small"
          startIcon={<ArrowBackIcon />}
          color="inherit"
          sx={{ color: "text.secondary", whiteSpace: "nowrap" }}
        >
          {t("study.outputs.backToOutputs")}
        </RouterButton>
        <Divider orientation="vertical" sx={{ height: 18 }} />
        <Typography
          component="h2"
          variant="subtitle2"
          noWrap
          title={outputName}
          sx={{ flex: 1, fontWeight: 600 }}
        >
          {outputName}
        </Typography>
        {action}
      </Stack>
      <Box sx={{ flex: 1, minHeight: 0 }}>{children}</Box>
    </ViewWrapper>
  );
}

export default OutputWorkspace;

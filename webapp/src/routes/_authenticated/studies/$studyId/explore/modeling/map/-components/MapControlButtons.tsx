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

import AddIcon from "@mui/icons-material/Add";
import RemoveIcon from "@mui/icons-material/Remove";
import SettingsIcon from "@mui/icons-material/Settings";
import { Box, Button, ButtonGroup, Tooltip } from "@mui/material";
import { useTranslation } from "react-i18next";
import { MAX_ZOOM_LEVEL, MIN_ZOOM_LEVEL } from "../-utils";

interface Props {
  onZoomIn: () => void;
  onZoomOut: () => void;
  onOpenConfig: () => void;
  zoomLevel: number;
}

function MapControlButtons({ onZoomIn, onZoomOut, onOpenConfig, zoomLevel }: Props) {
  const { t } = useTranslation();

  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        position: "absolute",
        bottom: 15,
        right: 15,
      }}
    >
      <ButtonGroup color="primary" orientation="vertical" variant="outlined" sx={{ mb: 2 }}>
        <Button
          aria-label={t("study.modeling.map.zoomIn")}
          onClick={onZoomIn}
          disabled={zoomLevel >= MAX_ZOOM_LEVEL}
        >
          <AddIcon />
        </Button>
        <Button
          aria-label={t("study.modeling.map.zoomOut")}
          onClick={onZoomOut}
          disabled={zoomLevel <= MIN_ZOOM_LEVEL}
        >
          <RemoveIcon />
        </Button>
      </ButtonGroup>
      <Tooltip title={t("global.settings")}>
        <Button onClick={onOpenConfig} variant="outlined" color="primary" sx={{ minWidth: 40 }}>
          <SettingsIcon />
        </Button>
      </Tooltip>
    </Box>
  );
}

export default MapControlButtons;

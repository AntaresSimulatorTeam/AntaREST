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

import { Box, styled, Typography } from "@mui/material";
import { darkColors, lightColors } from "../DataGrid/themes";

export const MatrixContainer = styled(Box)(({ theme }) => ({
  width: "100%",
  height: "100%",
  display: "flex",
  flexDirection: "column",
  gap: theme.spacing(1),
}));

export const MatrixHeader = styled(Box)(({ theme }) => ({
  display: "flex",
  gap: theme.spacing(1),
  flexWrap: "nowrap",
  alignItems: "center",
}));

export const MatrixTitle = styled(Typography)({
  fontSize: 20,
  fontWeight: 400,
  overflow: "hidden",
  textOverflow: "ellipsis",
  whiteSpace: "nowrap",
  minWidth: 100,
  flex: 1,
});

export const groupHeaderTheme = {
  dark: {
    bgHeader: darkColors.groupHeaderBg,
    bgHeaderHovered: darkColors.groupHeaderHover,
    textHeader: darkColors.text,
    textGroupHeader: darkColors.textMedium,
  },
  light: {
    bgHeader: lightColors.groupHeaderBg,
    bgHeaderHovered: lightColors.groupHeaderHover,
    textHeader: lightColors.text,
    textGroupHeader: lightColors.textMedium,
  },
};

export const dateTimeTheme = {
  dark: {
    bgCell: darkColors.dateTimeBg,
  },
  light: {
    bgCell: lightColors.dateTimeBg,
  },
};

export const aggregatesTheme = {
  dark: {
    bgCell: darkColors.aggregateBg,
    textDark: darkColors.text,
  },
  light: {
    bgCell: lightColors.aggregateBg,
    textDark: lightColors.text,
  },
};

export const aggregatesAvgTheme = {
  dark: {
    bgCell: darkColors.aggregateAvgBg,
    textDark: darkColors.text,
  },
  light: {
    bgCell: lightColors.aggregateAvgBg,
    textDark: lightColors.text,
  },
};

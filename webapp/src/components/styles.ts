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

import type { SxProps, Theme } from "@mui/material";

export const compactIconButtonSx = { width: 32, height: 32 };

export const flexContentSx = { flex: 1, minHeight: 0 };

export const listPanelStyles = {
  container: { minHeight: 0, minWidth: 0 },
  controls: { p: 1, pb: 0 },
  progress: { verticalAlign: "middle" },
} satisfies Record<string, SxProps<Theme>>;

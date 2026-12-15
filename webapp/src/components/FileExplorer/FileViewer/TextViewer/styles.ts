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

export const textContentSx = {
  p: 2,
  minHeight: 0,
  overflow: "auto",
  flex: 1,
  borderRadius: 1,
  bgcolor: "background.paper",
  color: "text.primary",
  fontFamily: "monospace",
  fontSize: "body2.fontSize",
  lineHeight: 1.5,
  whiteSpace: "pre",
} satisfies SxProps<Theme>;

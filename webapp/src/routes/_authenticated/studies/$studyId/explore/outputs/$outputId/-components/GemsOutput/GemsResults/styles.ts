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

const selectMaxWidth = "min(360px, 100%)";

export const resultSelectorStyles = {
  view: { minWidth: 112, maxWidth: selectMaxWidth },
  aggregation: { minWidth: "min(140px, 100%)", maxWidth: selectMaxWidth },
  year: { width: 88 },
} satisfies Record<string, SxProps<Theme>>;

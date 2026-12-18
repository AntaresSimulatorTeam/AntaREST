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

export const resultFilterStyles = {
  monteCarlo: { minWidth: 108, maxWidth: 1 },
  display: { minWidth: 112, maxWidth: 1 },
  temporality: { minWidth: 96 },
  year: { width: 80 },
  autocomplete: {
    width: 200,
    maxWidth: 1,
    "& input": { fontSize: "body2.fontSize", height: "auto" },
  },
} satisfies Record<string, SxProps<Theme>>;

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

// Allow clicking the search icon to focus the input.
export const searchAdornmentSx = { pointerEvents: "none" } satisfies SxProps<Theme>;

export function getSearchFieldSx(isFieldFilled: boolean) {
  return {
    minWidth: isFieldFilled ? 78 : 38,
    transition: "min-width 0.2s ease",
    ":focus-within": { minWidth: 150 },
  } satisfies SxProps<Theme>;
}

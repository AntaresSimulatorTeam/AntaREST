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

import { flexContentSx } from "@/components/styles";
import type { SxProps, Theme } from "@mui/material";

const columnLayout = { display: "flex", flexDirection: "column" } as const;

export const filterableGridStyles = {
  root: { ...columnLayout, width: 1, height: 1 },
  content: { ...columnLayout, ...flexContentSx },
  externalControls: { display: "none" },
} satisfies Record<string, SxProps<Theme>>;

export const actionDividerSx = { mx: 1 };

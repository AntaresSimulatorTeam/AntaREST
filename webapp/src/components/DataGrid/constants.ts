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

import type { RowMarkerOptions } from "node_modules/@glideapps/glide-data-grid/dist/dts/data-editor/data-editor";
import type { EnhancedRowMarkerOptions, StringRowMarkerOptions } from "./types";

////////////////////////////////////////////////////////////////
// Row Markers
////////////////////////////////////////////////////////////////

export const STRING_ROW_MARKER_KINDS = [
  "string",
  "clickable-string",
  "string-checkbox-visible",
] as const;

export const STRING_ROW_MARKER_KIND_TO_GLIDE_KIND = {
  string: "none",
  "clickable-string": "none",
  "string-checkbox-visible": "checkbox-visible",
} as const satisfies Record<StringRowMarkerOptions["kind"], RowMarkerOptions["kind"]>;

export const ROW_MARKER_KINDS_WITH_CHECKBOX = [
  "both",
  "checkbox-visible",
  "string-checkbox-visible",
] as const satisfies Array<EnhancedRowMarkerOptions["kind"]>;

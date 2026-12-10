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

import type { DataEditorProps, GridColumn, Theme } from "@glideapps/glide-data-grid";
import { darkTheme } from "./themes";
import type { RowMarkers, RowMarkersOptions, StringRowMarkerOptions } from "./types";

const STRING_KIND_TO_GLIDE_KIND = {
  string: "none",
  "clickable-string": "none",
  "string-checkbox-visible": "checkbox-visible",
} as const satisfies Record<StringRowMarkerOptions["kind"], RowMarkersOptions["kind"]>;

const KIND_WITH_CHECKBOX = [
  "both",
  "checkbox-visible",
  "string-checkbox-visible",
] as const satisfies Array<RowMarkersOptions["kind"]>;

export function toRowMarkerOptions(rowMarkers: RowMarkers): RowMarkersOptions {
  return typeof rowMarkers === "string" ? { kind: rowMarkers } : rowMarkers;
}

export function isStringRowMarkerOptions(
  rowMarkerOptions: RowMarkersOptions,
): rowMarkerOptions is StringRowMarkerOptions {
  return (
    rowMarkerOptions.kind === "string" ||
    rowMarkerOptions.kind === "clickable-string" ||
    rowMarkerOptions.kind === "string-checkbox-visible"
  );
}

export function buildStringRowMarkerColumn(isDarkMode: boolean, width?: number): GridColumn {
  return {
    id: "",
    title: "",
    width,
    themeOverride: {
      bgCell: isDarkMode ? darkTheme.bgHeader : "#efeff1",
    },
  };
}

export function toGlideRowMarkers(
  options: RowMarkersOptions,
  isDarkMode: boolean,
): DataEditorProps["rowMarkers"] {
  if (options.kind === "none") {
    return options;
  }

  const theme: Partial<Theme> = {
    bgCell: isDarkMode ? darkTheme.bgHeader : "#efeff1",
  };

  if (isStringRowMarkerOptions(options)) {
    const kind = STRING_KIND_TO_GLIDE_KIND[options.kind];
    return kind === "none" ? kind : { kind, theme };
  }

  return { theme, ...options };
}

export function isRowMarkersWithCheckbox(rowMarkers: RowMarkers): boolean {
  const options = toRowMarkerOptions(rowMarkers);
  return KIND_WITH_CHECKBOX.includes(options.kind);
}

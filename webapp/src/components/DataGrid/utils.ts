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
import {
  ROW_MARKER_KINDS_WITH_CHECKBOX,
  STRING_ROW_MARKER_KIND_TO_GLIDE_KIND,
  STRING_ROW_MARKER_KINDS,
} from "./constants";
import { darkTheme } from "./themes";
import type { EnhancedRowMarkerOptions, EnhancedRowMarkers, StringRowMarkerOptions } from "./types";

////////////////////////////////////////////////////////////////
// Row Markers
////////////////////////////////////////////////////////////////

/**
 * Checks if the given kind is a string row marker kind.
 *
 * @param kind - The kind of row marker to check.
 * @returns True if the kind is a string row marker kind, false otherwise.
 */
export function isStringRowMarkerKind(kind: string): kind is StringRowMarkerOptions["kind"] {
  return STRING_ROW_MARKER_KINDS.includes(kind);
}

/**
 * Checks if the given row marker options are string row marker options.
 *
 * @param rowMarkerOptions - The row marker options to check.
 * @returns True if the row marker options are string row marker options, false otherwise.
 */
export function isStringRowMarkerOptions(
  rowMarkerOptions: EnhancedRowMarkerOptions,
): rowMarkerOptions is StringRowMarkerOptions {
  return isStringRowMarkerKind(rowMarkerOptions.kind);
}

/**
 * Builds a string row marker column for the data grid.
 *
 * @param isDarkMode - Whether the dark mode theme should be applied.
 * @param width - The width of the column. If not provided, the default width will be used.
 * @returns The grid column configuration for the string row marker.
 */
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

/**
 * Converts the given row markers to row marker options.
 *
 * @param rowMarkers - The row markers to convert.
 * @returns The corresponding row marker options.
 */
export function toRowMarkerOptions(rowMarkers: EnhancedRowMarkers): EnhancedRowMarkerOptions {
  return typeof rowMarkers === "string" ? { kind: rowMarkers } : rowMarkers;
}

/**
 * Converts the given row marker options to Glide row markers for the data grid.
 *
 * @param options - The row marker options to convert.
 * @param isDarkMode - Whether the dark mode theme should be applied.
 * @returns The corresponding Glide row markers.
 */
export function toGlideRowMarkers(
  options: EnhancedRowMarkerOptions,
  isDarkMode: boolean,
): DataEditorProps["rowMarkers"] {
  if (options.kind === "none") {
    return options;
  }

  const theme: Partial<Theme> = {
    bgCell: isDarkMode ? darkTheme.bgHeader : "#efeff1",
  };

  if (isStringRowMarkerOptions(options)) {
    const kind = STRING_ROW_MARKER_KIND_TO_GLIDE_KIND[options.kind];
    return kind === "none" ? kind : { kind, theme };
  }

  return { theme, ...options };
}

/**
 * Checks if the given row markers include a checkbox.
 *
 * @param rowMarkers - The row markers to check.
 * @returns True if the row markers include a checkbox, false otherwise.
 */
export function isRowMarkersWithCheckbox(rowMarkers: EnhancedRowMarkers): boolean {
  const options = toRowMarkerOptions(rowMarkers);
  return ROW_MARKER_KINDS_WITH_CHECKBOX.includes(options.kind);
}

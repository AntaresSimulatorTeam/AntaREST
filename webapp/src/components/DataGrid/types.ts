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

import type { DataEditorProps, GridSelection } from "@glideapps/glide-data-grid";
import type { STRING_ROW_MARKER_KINDS } from "./constants";

export interface StringRowMarkerOptions {
  kind: (typeof STRING_ROW_MARKER_KINDS)[number];
  getTitle?: (rowIndex: number) => string;
  width?: number;
}

export type EnhancedRowMarkers =
  | NonNullable<DataEditorProps["rowMarkers"]>
  | StringRowMarkerOptions["kind"]
  | StringRowMarkerOptions;

export type EnhancedRowMarkerOptions = Exclude<EnhancedRowMarkers, string>;

export interface DataGridHandle {
  /**
   * Grows the given columns to the new widths (never shrinks them).
   *
   * Lets callers (e.g. a paste handler) grow columns without resetting `columns`
   * from props, which would discard the user's manual resizes.
   *
   * @param updates - New widths, keyed by column id.
   */
  resizeColumns: (updates: Map<string, number>) => void;
}

export interface DataGridProps extends Omit<DataEditorProps, "rowMarkers" | "theme"> {
  ref?: React.Ref<DataGridHandle>;
  /** Omit or pass undefined for internal selection state; keep the control mode stable while mounted. */
  gridSelection?: GridSelection;
  /**
   * Emitted whenever the grid selection changes.
   *
   * Unlike Glide's `DataEditor`, specifying this function does NOT make the selection
   * controlled: the selection is controlled only if `gridSelection` is provided.
   * Without it, the selection is managed internally and this callback only notifies changes.
   *
   * @param newSelection - The new selection.
   */
  onGridSelectionChange?: DataEditorProps["onGridSelectionChange"];
  rowMarkers?: EnhancedRowMarkers;
  enableColumnResize?: boolean;
  readOnly?: boolean;
  isLoading?: boolean;
}

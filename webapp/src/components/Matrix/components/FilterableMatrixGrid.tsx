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

import { Box } from "@mui/material";
import { useMemo } from "react";
import { MatrixProvider } from "../context/MatrixContext";
import type { TimeFrequencyType } from "../shared/types";
import MatrixFilter from "./MatrixFilter";
import type { MatrixFilterProps } from "./MatrixFilter/types";
import MatrixGrid, { type MatrixGridProps } from "./MatrixGrid";
import { filterableGridStyles } from "./styles";

export interface FilterableMatrixGridProps extends MatrixGridProps {
  /**
   * Dates for temporal filters when rowHeaders supplies custom labels.
   * Built-in date columns already provide these through dateTime.
   */
  rowDates?: Date[];
  timeFrequency?: TimeFrequencyType;
  /** Remembers this study and view's filters in memory. */
  filterPersistence?: MatrixFilterProps["persistence"];
  ref?: MatrixFilterProps["ref"];
}

function FilterableMatrixGrid({
  data,
  rows,
  columns,
  sourceColumnIndices,
  dateTime,
  rowDates = dateTime?.values,
  aggregates,
  rowHeaders,
  onCellEdit,
  onMultipleCellsEdit,
  readOnly = true,
  showPercent,
  showStats = true,
  timeFrequency,
  filterPersistence,
  ref,
}: FilterableMatrixGridProps) {
  // Create minimal context value for MatrixProvider
  // Only includes what's necessary for filtering functionality
  const contextValue = useMemo(
    () => ({
      // State required by MatrixProvider
      currentState: { data, aggregates: aggregates || {} },
      isSubmitting: false,
      updateCount: 0,
      aggregateTypes: [],

      // Stub implementations for functions we don't use
      setMatrixData: () => {
        // No-op: We don't modify data in this component
      },
      undo: () => {
        // No-op: No undo functionality needed
      },
      redo: () => {
        // No-op: No redo functionality needed
      },
      canUndo: false,
      canRedo: false,
      isDirty: false,
    }),
    [data, aggregates],
  );

  // Both built-in date columns and custom headers can represent a time series.
  const isTimeSeries = !!rowDates?.length;

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <MatrixProvider {...contextValue}>
      <Box sx={filterableGridStyles.root}>
        {/* Hidden MatrixFilter that can be triggered from outside via ref */}
        <Box sx={filterableGridStyles.externalControls}>
          <MatrixFilter
            ref={ref}
            rowDates={rowDates}
            isTimeSeries={isTimeSeries}
            timeFrequency={timeFrequency}
            persistence={filterPersistence}
            sourceColumnIndices={sourceColumnIndices}
            readOnly={readOnly}
          />
        </Box>

        <Box sx={filterableGridStyles.content}>
          <MatrixGrid
            data={data}
            rows={rows}
            columns={columns}
            sourceColumnIndices={sourceColumnIndices}
            dateTime={dateTime}
            aggregates={aggregates}
            rowHeaders={rowHeaders}
            width="100%"
            height="100%"
            onCellEdit={onCellEdit}
            onMultipleCellsEdit={onMultipleCellsEdit}
            readOnly={readOnly}
            showPercent={showPercent}
            showStats={showStats}
          />
        </Box>
      </Box>
    </MatrixProvider>
  );
}

export default FilterableMatrixGrid;

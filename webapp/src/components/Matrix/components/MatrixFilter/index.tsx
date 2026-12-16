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

import { hasFilterValues } from "@/redux/ducks/matrixFilters";
import CloseIcon from "@mui/icons-material/Close";
import FilterAltOffIcon from "@mui/icons-material/FilterAltOff";
import { Box, Divider, Drawer, IconButton, Tooltip } from "@mui/material";
import { useCallback, useImperativeHandle, useLayoutEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useMatrixContext } from "../../context/MatrixContext";
import ColumnFilter from "./ColumnFilter";
import FilterControls from "./components/FilterControls";
import { useFilteredData } from "./hooks/useFilteredData";
import { useMatrixFilter } from "./hooks/useMatrixFilter";
import MatrixFilterButton from "./MatrixFilterButton";
import MultiRowFilter from "./MultiRowFilter";
import Operations from "./Operations";
import SelectionSummary from "./SelectionSummary";
import { COMPONENT_DIMENSIONS, DRAWER_STYLES } from "./styles";
import type { MatrixFilterProps } from "./types";
import { extractDatesInfo, getMatrixDimensions } from "./utils";

function MatrixFilter({
  sourceColumnIndices,
  rowDates,
  isTimeSeries,
  timeFrequency,
  readOnly,
  persistence,
  ref,
}: MatrixFilterProps) {
  const { t } = useTranslation();
  const { currentState, setFilterPreview } = useMatrixContext();

  // Defer the drawer and its calendar until first use, then keep the controls mounted.
  const [isDrawerOpen, setIsDrawerOpen] = useState<boolean>();
  const hasOpenedDrawer = isDrawerOpen !== undefined;

  // Matrix dimensions
  const { rowCount, columnCount: dataColumnCount } = useMemo(
    () => getMatrixDimensions(currentState.data),
    [currentState.data],
  );
  const columnCount = sourceColumnIndices?.length ?? dataColumnCount;

  // Filter state and operations
  const { filter, setFilter, setOperation, toggleFilter, resetFilters, applyOperation } =
    useMatrixFilter({
      rowCount,
      columnCount,
      timeFrequency,
      persistence,
    });

  // Restored filters must already apply on the first render, even with the drawer closed.
  const needsDates = hasOpenedDrawer || (filter.active && filter.rowsFilters.some(hasFilterValues));
  const datesInfo = useMemo(
    () => (needsDates && rowDates?.length ? extractDatesInfo(rowDates) : undefined),
    [needsDates, rowDates],
  );

  // Filtered data based on current filter settings
  const currentFilteredData = useFilteredData({
    filter,
    datesInfo,
    isTimeSeries,
    timeFrequency,
    rowCount,
    columnCount,
    sourceColumnIndices,
  });

  // Apply restored filters before displaying the newly mounted matrix.
  useLayoutEffect(() => {
    setFilterPreview({
      active: filter.active,
      criteria: currentFilteredData,
    });
  }, [filter.active, currentFilteredData, setFilterPreview]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleDrawerToggle = useCallback(() => {
    setIsDrawerOpen((prev) => !prev);
  }, []);

  const handleFilterToggle = useCallback(() => {
    toggleFilter();
  }, [toggleFilter]);

  const handleApplyOperation = useCallback(() => {
    applyOperation(currentFilteredData);
  }, [applyOperation, currentFilteredData]);

  // Expose the drawer toggle and filter state to toolbars outside the matrix.
  // A restored filter can be active before the user opens the drawer.
  useImperativeHandle(
    ref,
    () => ({
      active: filter.active,
      toggleFilter: handleDrawerToggle,
    }),
    [filter.active, handleDrawerToggle],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <MatrixFilterButton active={filter.active} onClick={handleDrawerToggle} size="medium" />

      <Drawer
        anchor="right"
        open={!!isDrawerOpen}
        onClose={handleDrawerToggle}
        keepMounted={hasOpenedDrawer} // Makes subsequent openings smoother
        // hideBackdrop={true} removes the backdrop DOM element entirely,
        // eliminating the click target that triggers onClose.
        // Using transparent backdrop preserves the invisible click target
        // for pointer events while removing the visual overlay.
        slotProps={{ backdrop: { sx: DRAWER_STYLES.backdrop } }}
        PaperProps={{ sx: DRAWER_STYLES.paper }}
        transitionDuration={COMPONENT_DIMENSIONS.drawer.transitionDuration}
        sx={DRAWER_STYLES.root}
      >
        <Box sx={DRAWER_STYLES.header}>
          <FilterControls isFilterActive={filter.active} onToggleFilter={handleFilterToggle} />
          <Box sx={DRAWER_STYLES.actions}>
            <Tooltip title={t("matrix.filter.resetFilters")}>
              <IconButton onClick={resetFilters} size="small">
                <FilterAltOffIcon fontSize="small" />
              </IconButton>
            </Tooltip>
            <Tooltip title={t("matrix.filter.close")}>
              <IconButton onClick={handleDrawerToggle} size="small">
                <CloseIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        </Box>

        <Box sx={DRAWER_STYLES.summary}>
          <SelectionSummary filteredData={currentFilteredData} />
        </Box>

        <Divider sx={DRAWER_STYLES.divider} />

        <Box sx={DRAWER_STYLES.scrollableContent}>
          <ColumnFilter
            key={persistence?.key}
            filter={filter}
            setFilter={setFilter}
            columnCount={columnCount}
          />

          <MultiRowFilter
            filter={filter}
            setFilter={setFilter}
            datesInfo={datesInfo}
            timeFrequency={timeFrequency}
          />

          {!readOnly && (
            <Operations
              filter={filter}
              setOperation={setOperation}
              onApplyOperation={handleApplyOperation}
            />
          )}
        </Box>
      </Drawer>
    </>
  );
}

export default MatrixFilter;

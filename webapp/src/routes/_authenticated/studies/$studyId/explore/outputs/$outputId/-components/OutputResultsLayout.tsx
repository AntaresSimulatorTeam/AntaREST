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

import ListPanel, { type ListPanelItem } from "@/components/ListPanel";
import { renderListItem } from "@/components/page/list/utils";
import SplitView from "@/components/page/SplitView";
import { Box, ListItemButton, Paper } from "@mui/material";

const NAV_MIN_WIDTH = 200;
const NAV_MAX_WIDTH = 432;
const RESULTS_MIN_WIDTH = 800;
const GUTTER_WIDTH = 3;
const MAX_SIZES = [NAV_MAX_WIDTH, Infinity];

interface Props {
  splitId: string;
  category: React.ReactNode;
  navigationLabel: string;
  searchPlaceholder: string;
  list: ListPanelItem[];
  /** GEMS resets search per view. Legacy shares the same search across areas and links. */
  listKey?: string;
  value: string | undefined;
  onSelect: (id: string) => void;
  multipleSearch?: boolean;
  disableSearch?: boolean;
  children: React.ReactNode;
}

function OutputResultsLayout({
  splitId,
  category,
  navigationLabel,
  searchPlaceholder,
  list,
  listKey,
  value,
  onSelect,
  multipleSearch,
  disableSearch,
  children,
}: Props) {
  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <SplitView
      splitId={splitId}
      minSize={[NAV_MIN_WIDTH, 0]}
      maxSize={MAX_SIZES}
      gutterSize={GUTTER_WIDTH}
    >
      <Box
        component="nav"
        aria-label={navigationLabel}
        sx={{
          display: "grid",
          gridTemplateRows: "auto minmax(0, 1fr)",
          gridTemplateColumns: "minmax(0, 1fr)",
          // Split.js restores percentages. Keep the results at 800px when possible,
          // but still let navigation grow to 30% on narrower screens.
          minWidth: `min(${NAV_MIN_WIDTH}px, 40%)`,
          maxWidth: `min(${NAV_MAX_WIDTH}px, max(30%, 100% - ${RESULTS_MIN_WIDTH + GUTTER_WIDTH}px))`,
          bgcolor: "background.paper",
        }}
      >
        <Box sx={{ px: 1, pt: 1.5 }}>{category}</Box>
        <ListPanel
          key={listKey}
          list={list}
          multipleSearch={multipleSearch}
          disableSearch={disableSearch}
          searchPlaceholder={searchPlaceholder}
          renderItem={(item) => (
            <ListItemButton
              selected={value === item.id}
              sx={{ px: 1.5, py: 0.25 }}
              aria-current={value === item.id ? "true" : undefined}
              onClick={() => onSelect(item.id)}
            >
              {renderListItem(item)}
            </ListItemButton>
          )}
        />
      </Box>
      <Paper
        square
        sx={{
          flex: 1,
          minWidth: 0,
          position: "relative",
          display: "flex",
          flexDirection: "column",
          gap: 1,
          p: 1,
          pt: 0.5,
          overflow: "hidden",
        }}
      >
        {children}
      </Paper>
    </SplitView>
  );
}

export default OutputResultsLayout;

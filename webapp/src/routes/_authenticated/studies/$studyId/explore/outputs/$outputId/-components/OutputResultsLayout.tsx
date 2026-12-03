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
import { Box, ListItemButton } from "@mui/material";

interface Props {
  splitId: string;
  category: React.ReactNode;
  navigationLabel: string;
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
    <SplitView splitId={splitId} minSize={[270, 150]}>
      <Box
        component="nav"
        aria-label={navigationLabel}
        sx={{
          display: "grid",
          gridTemplateRows: "auto minmax(0, 1fr)",
          minWidth: "min(270px, 45%)",
          bgcolor: "background.paper",
        }}
      >
        <Box sx={{ px: 1, pt: 2, pb: 1 }}>{category}</Box>
        <ListPanel
          key={listKey}
          list={list}
          multipleSearch={multipleSearch}
          disableSearch={disableSearch}
          renderItem={(item) => (
            <ListItemButton
              selected={value === item.id}
              aria-current={value === item.id ? "true" : undefined}
              onClick={() => onSelect(item.id)}
            >
              {renderListItem(item)}
            </ListItemButton>
          )}
        />
      </Box>
      <Box sx={{ flex: 1, minWidth: 0, minHeight: 0, overflow: "auto" }}>{children}</Box>
    </SplitView>
  );
}

export default OutputResultsLayout;

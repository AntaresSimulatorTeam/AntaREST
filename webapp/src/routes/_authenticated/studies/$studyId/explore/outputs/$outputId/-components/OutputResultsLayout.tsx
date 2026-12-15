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
import { resultsLayoutStyles, resultsSplitSizes } from "./styles";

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
    <SplitView splitId={splitId} {...resultsSplitSizes}>
      <Box component="nav" aria-label={navigationLabel} sx={resultsLayoutStyles.navigation}>
        <Box sx={resultsLayoutStyles.category}>{category}</Box>
        <ListPanel
          key={listKey}
          list={list}
          multipleSearch={multipleSearch}
          disableSearch={disableSearch}
          searchPlaceholder={searchPlaceholder}
          renderItem={(item) => (
            <ListItemButton
              selected={value === item.id}
              sx={resultsLayoutStyles.item}
              aria-current={value === item.id ? "true" : undefined}
              onClick={() => onSelect(item.id)}
            >
              {renderListItem(item)}
            </ListItemButton>
          )}
        />
      </Box>
      <Paper square sx={resultsLayoutStyles.results}>
        {children}
      </Paper>
    </SplitView>
  );
}

export default OutputResultsLayout;

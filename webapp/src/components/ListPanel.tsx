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

import { isSearchMatching } from "@/utils/stringUtils";
import AddIcon from "@mui/icons-material/Add";
import {
  Button,
  CircularProgress,
  List,
  ListItem,
  Stack,
  Tooltip,
  type ListItemProps,
} from "@mui/material";
import React, { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import CustomScrollbar from "./CustomScrollbar";
import SearchFE from "./fieldEditors/SearchFE";
import SearchMultipleFE from "./fieldEditors/SearchMultipleFE";
import { flexContentSx, listPanelStyles } from "./styles";

export interface ListPanelItem {
  id: string;
  label: string;
  icon?: React.ReactNode;
  loading?: boolean;
}

export interface ListPanelProps<TItem extends ListPanelItem = ListPanelItem> {
  list: TItem[];
  onAdd?: VoidFunction;
  actions?: React.ReactNode;
  disableSearch?: boolean;
  searchPlaceholder?: string;
  multipleSearch?: boolean;
  slotProps?: {
    listItem?: Omit<ListItemProps, "children">;
  };
  /**
   * Custom renderer for each list item's content (rendered inside MUI's ListItem)
   */
  renderItem: (item: TItem) => React.ReactNode;
}

function ListPanel<TItem extends ListPanelItem>({
  list,
  onAdd,
  actions,
  renderItem,
  disableSearch = false,
  searchPlaceholder,
  multipleSearch = false,
  slotProps,
}: ListPanelProps<TItem>) {
  const [searchValues, setSearchValues] = useState<string[]>([]);
  // Used when `multipleSearch` is true to keep track of the current input value
  const [inputSearchValue, setInputSearchValue] = useState("");
  const [previousMultipleSearch, setPreviousMultipleSearch] = useState(multipleSearch);
  const { t } = useTranslation();
  const hasActions = !!onAdd || !!actions;

  const filteredList = useMemo(() => {
    const searches =
      multipleSearch && inputSearchValue ? [...searchValues, inputSearchValue] : searchValues;

    if (disableSearch || searches.length === 0) {
      return list;
    }

    return list.filter((item) => isSearchMatching(searches, item.label));
  }, [multipleSearch, searchValues, inputSearchValue, disableSearch, list]);

  // An effect can run again even when `multipleSearch` hasn't changed.
  // Compare modes during render to avoid clearing the user's filter in that case.
  if (previousMultipleSearch !== multipleSearch) {
    setPreviousMultipleSearch(multipleSearch);
    setSearchValues([]);
    setInputSearchValue("");
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Stack direction="column" sx={listPanelStyles.container}>
      {hasActions && (
        <Stack spacing={1} sx={listPanelStyles.controls}>
          {onAdd && (
            <Button startIcon={<AddIcon />} variant="contained" onClick={onAdd}>
              {t("global.add")}
            </Button>
          )}
          {actions}
        </Stack>
      )}
      {!disableSearch &&
        list.length > 0 &&
        (multipleSearch ? (
          <SearchMultipleFE
            placeholder={searchPlaceholder}
            value={searchValues}
            onSearchValuesChange={setSearchValues}
            onInputValueChange={setInputSearchValue}
            size="extra-small"
            fullWidth
            sx={listPanelStyles.controls}
          />
        ) : (
          <SearchFE
            placeholder={searchPlaceholder}
            value={searchValues[0] || ""}
            onSearchValueChange={(value) => setSearchValues(value ? [value] : [])}
            size="extra-small"
            fullWidth
            sx={listPanelStyles.controls}
          />
        ))}
      <CustomScrollbar style={flexContentSx}>
        <List dense>
          {filteredList.map((item) => (
            <Tooltip key={item.id} title={item.label} placement="right">
              <ListItem
                disablePadding
                secondaryAction={
                  item.loading && (
                    <CircularProgress color="inherit" size={16} sx={listPanelStyles.progress} />
                  )
                }
                {...slotProps?.listItem}
              >
                {renderItem(item)}
              </ListItem>
            </Tooltip>
          ))}
        </List>
      </CustomScrollbar>
    </Stack>
  );
}

export default ListPanel;

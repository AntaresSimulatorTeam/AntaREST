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

import RouterTreeItem from "@/components/router/RouterTreeItem";
import HomeIcon from "@mui/icons-material/Home";
import { Box, Tooltip } from "@mui/material";
import type { FileExplorerHandlers } from "./types";
import {
  getTreeItemIcon,
  getTreeItemType,
  isTreeItemFolder,
  ROOT_FOLDER_PATH,
  type TreeItemData,
} from "./utils";

interface Props {
  path: string;
  item: TreeItemData;
  getItemLinkOptions: FileExplorerHandlers["getItemLinkOptions"];
  disabled?: boolean;
}

function FileTreeItem({ item: treeData, path, getItemLinkOptions, disabled }: Props) {
  const name = isTreeItemFolder(treeData) ? treeData.name : treeData;
  const isRoot = path === ROOT_FOLDER_PATH;
  const Icon = isRoot ? null : getTreeItemIcon(getTreeItemType(treeData));

  return (
    <RouterTreeItem
      {...getItemLinkOptions(path)}
      itemId={path}
      label={
        <Tooltip title={name}>
          <Box sx={{ display: "flex" }}>
            {Icon && <Icon sx={{ width: 20, height: "auto", p: 0.2, mr: 0.5 }} />}
            <Box
              sx={{
                textOverflow: "ellipsis",
                overflow: "hidden",
                whiteSpace: "nowrap",
              }}
            >
              {name}
            </Box>
          </Box>
        </Tooltip>
      }
      disabled={disabled}
      slots={isRoot ? { iconContainer: HomeIcon } : undefined}
    >
      {isTreeItemFolder(treeData) &&
        [...treeData.directories, ...treeData.files].map((data) => {
          const itemName = isTreeItemFolder(data) ? data.name : data;

          return (
            <FileTreeItem
              key={itemName}
              path={path ? `${path}/${itemName}` : itemName}
              item={data}
              getItemLinkOptions={getItemLinkOptions}
              disabled={disabled}
            />
          );
        })}
    </RouterTreeItem>
  );
}

export default FileTreeItem;

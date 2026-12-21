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

import type { FilesTree } from "@/services/api/files/types";
import { getParentPaths } from "@/utils/pathUtils";
import { SimpleTreeView } from "@mui/x-tree-view";
import { useState } from "react";
import FileTreeItem from "./FileTreeItem";
import type { FileExplorerHandlers } from "./types";
import { ROOT_FOLDER_NAME, ROOT_FOLDER_PATH } from "./utils";

interface Props {
  tree: FilesTree;
  /**
   * Path of the selected item, relative to the tree root.
   * Must not be `undefined` to keep `SimpleTreeView` controlled.
   */
  selectedPath: string | null;
  /** Builds the link options of an item, so that selecting it updates the URL. */
  getItemLinkOptions: FileExplorerHandlers["getItemLinkOptions"];
  rootLabel?: string;
  disabled?: boolean;
}

/**
 * Displays a files tree, where each item is a link built with `getItemLinkOptions`.
 *
 * @param props - The component props.
 * @param props.tree - The files tree to display.
 * @param props.selectedPath - The path of the selected item, or `null` if none.
 * @param props.getItemLinkOptions - Builds the link options of the item at the given path.
 * @param [props.rootLabel] - The label of the root folder.
 * @param [props.disabled] - Whether the items are disabled (e.g. while the tree is reloading).
 * @returns The files tree.
 */
function FileTree({
  tree,
  selectedPath,
  getItemLinkOptions,
  rootLabel = ROOT_FOLDER_NAME,
  disabled,
}: Props) {
  // Kept here so expanded items survive a reload of the tree
  const [expandedItems, setExpandedItems] = useState<string[]>([]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleExpandedItemsChange = (_event: React.SyntheticEvent | null, itemIds: string[]) => {
    setExpandedItems(itemIds);
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  // `SimpleTreeView` must be controlled because the selected item can be changed by code
  // (e.g. a link outside the tree, or the URL at mount).
  // The use of `selectedItems` and `expandedItems` makes the component controlled.

  return (
    <SimpleTreeView
      multiSelect={false}
      selectedItems={selectedPath}
      expandedItems={[
        // Disable the collapse of the root folder by always including it in the expanded items
        ROOT_FOLDER_PATH,
        ...expandedItems,
        // Needed when the selected item is changed by code
        ...(selectedPath ? getParentPaths(selectedPath) : []),
      ]}
      onExpandedItemsChange={handleExpandedItemsChange}
    >
      <FileTreeItem
        path={ROOT_FOLDER_PATH}
        item={{ ...tree, name: rootLabel }}
        getItemLinkOptions={getItemLinkOptions}
        disabled={disabled}
      />
    </SimpleTreeView>
  );
}

export default FileTree;

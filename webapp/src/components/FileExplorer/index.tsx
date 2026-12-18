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

import ErrorView from "@/components/page/ErrorView";
import SplitView from "@/components/page/SplitView";
import RefetchErrorAlert from "@/components/queries/RefetchErrorAlert";
import type { FilesTree } from "@/services/api/files/types";
import { getErrorMessage } from "@/utils/apiUtils";
import { buildKey } from "@/utils/reactUtils";
import { Box, Button, Skeleton, Stack } from "@mui/material";
import type { UseQueryResult } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import FileTree from "./FileTree";
import FileViewer from "./FileViewer";
import type { FileExplorerHandlers } from "./types";
import { getTreeItemInfo, ROOT_FOLDER_NAME } from "./utils";

export interface FileExplorerProps extends FileExplorerHandlers {
  /** Identifier used to persist the sizes of the tree and viewer panes. */
  splitId: string;
  treeQuery: UseQueryResult<FilesTree>;
  /** Path of the selected item, relative to the tree root (the root folder if omitted). */
  selectedPath?: string;
  rootLabel?: string;
}

/**
 * Displays a files tree next to a viewer of the selected file or folder.
 *
 * Read-only by default: see {@link FileExplorerHandlers} for the handlers that allow edition.
 *
 * @param props - The component props.
 * @param props.splitId - Identifier used to persist the sizes of the panes.
 * @param props.treeQuery - The query of the files tree.
 * @param [props.selectedPath] - The path of the selected item (the root folder if omitted).
 * @param [props.rootLabel] - The label of the root folder.
 * @returns The file explorer.
 */
function FileExplorer({
  splitId,
  treeQuery,
  selectedPath,
  rootLabel = ROOT_FOLDER_NAME,
  ...handlers
}: FileExplorerProps) {
  const { t } = useTranslation();
  const { data: tree, isFetching } = treeQuery;
  const selectedItem = tree ? getTreeItemInfo(tree, selectedPath, rootLabel) : null;

  const retryButton = (props: { color?: "inherit" }) => (
    <Button {...props} disabled={isFetching} onClick={() => treeQuery.refetch()}>
      {t("global.retry")}
    </Button>
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (treeQuery.isError && !tree) {
    return <ErrorView error={getErrorMessage(treeQuery.error)} primaryActions={retryButton({})} />;
  }

  return (
    <Stack className="FileExplorer" direction="column" sx={{ height: 1 }}>
      <RefetchErrorAlert
        isRefetchError={treeQuery.isRefetchError}
        error={treeQuery.error}
        action={retryButton({ color: "inherit" })}
        flexItem
      />
      <Box sx={{ flex: 1, minHeight: 0 }}>
        <SplitView splitId={splitId}>
          <Box sx={{ p: 1, overflow: "auto" }}>
            {tree ? (
              <FileTree
                tree={tree}
                selectedPath={selectedItem?.path ?? null}
                getItemLinkOptions={handlers.getItemLinkOptions}
                rootLabel={rootLabel}
                disabled={isFetching}
              />
            ) : (
              Array.from({ length: 3 }).map((_, index) => (
                <Skeleton key={buildKey("skeleton", index)} height={32} />
              ))
            )}
          </Box>
          <Box>
            {selectedItem && (
              <FileViewer
                key={selectedItem.path}
                item={selectedItem}
                isTreeFetching={isFetching}
                {...handlers}
              />
            )}
          </Box>
        </SplitView>
      </Box>
    </Stack>
  );
}

export default FileExplorer;

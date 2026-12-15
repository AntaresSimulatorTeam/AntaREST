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

import type { UseQueryOptions } from "@tanstack/react-query";
import type { ToOptions } from "@tanstack/react-router";
import type { TreeItemInfo } from "./utils";

/**
 * Query options that read the original bytes of a file, such as a domain's `queryOptions`.
 *
 * The query key is `any` so that options with a precise key fit: `UseQueryOptions` is not
 * assignable across key types (its `enabled` and `queryFn` take the key as a parameter),
 * and a generic key is not inferred the same way by every TypeScript version.
 */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type FileContentQueryOptions = UseQueryOptions<Blob, Error, Blob, any>;

/**
 * Handlers that connect `FileExplorer` to a data source.
 *
 * The optional handlers enable the editing features. Without them, the explorer is read-only.
 * Handlers that modify data must refresh the queries they affect (e.g. the tree or the file content).
 */
export interface FileExplorerHandlers {
  /**
   * Returns the link of an item, in the tree and in the folder listing.
   * The selected item is read from the URL, so the link must set it.
   */
  getItemLinkOptions: (path: string) => ToOptions;
  /** Returns the query that reads a file, to display or download it. */
  getFileContentQueryOptions: (path: string) => FileContentQueryOptions;
  /**
   * Saves a file. Called when clicking on Save.
   * If set, files whose viewer supports editing (e.g. text, JSON) become editable,
   * and leaving with unsaved changes asks for confirmation.
   */
  onSaveFile?: (item: TreeItemInfo, file: File) => Promise<unknown>;
  /**
   * Deletes an item. Called after confirmation.
   * If set, a delete action is added to the menu of each item in the folder listing.
   */
  onDelete?: (item: TreeItemInfo) => Promise<unknown>;
  /** Renders extra actions (e.g. upload) in the header of the displayed item. */
  renderActions?: (item: TreeItemInfo) => React.ReactNode;
}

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

import type { FileContentQueryOptions, FileExplorerHandlers } from "../types";
import type { TreeItemInfo } from "../utils";

export interface ViewerProps
  extends Pick<FileExplorerHandlers, "getItemLinkOptions" | "onSaveFile" | "onDelete"> {
  item: TreeItemInfo;
  contentQueryOptions: FileContentQueryOptions;
  /** Extra actions displayed in the menu bar. */
  actions?: React.ReactNode;
  onDownload: () => Promise<void>;
}

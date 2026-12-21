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

import BackdropLoading from "@/components/loaders/BackdropLoading";
import ViewWrapper from "@/components/page/ViewWrapper";
import useEnqueueErrorSnackbar from "@/hooks/useEnqueueErrorSnackbar";
import { downloadFile } from "@/utils/fileUtils";
import { toError } from "@/utils/fnUtils";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import type { FileExplorerHandlers } from "../types";
import type { TreeItemInfo } from "../utils";
import FolderViewer from "./FolderViewer";
import ImageViewer from "./ImageViewer";
import JsonViewer from "./JsonViewer";
import TextViewer from "./TextViewer";
import UnsupportedViewer from "./UnsupportedViewer";

interface Props extends FileExplorerHandlers {
  item: TreeItemInfo;
  isTreeFetching: boolean;
}

function FileViewer({
  item,
  isTreeFetching,
  getFileContentQueryOptions,
  renderActions,
  ...handlers
}: Props) {
  const { t } = useTranslation();
  const queryClient = useQueryClient();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();
  const contentQueryOptions = getFileContentQueryOptions(item.path);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleDownload = async () => {
    try {
      const blob = await queryClient.fetchQuery(contentQueryOptions);
      downloadFile(blob, item.name);
    } catch (error) {
      enqueueErrorSnackbar(t("studies.error.retrieveData"), toError(error));
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  const renderViewer = () => {
    const viewerProps = {
      ...handlers,
      item,
      contentQueryOptions,
      actions: renderActions?.(item),
      onDownload: handleDownload,
    };

    switch (item.type) {
      case "folder":
        return <FolderViewer {...viewerProps} />;
      case "json":
        return <JsonViewer {...viewerProps} />;
      case "text":
        return <TextViewer {...viewerProps} />;
      case "image":
        return <ImageViewer {...viewerProps} />;
      case "unsupported":
        return <UnsupportedViewer {...viewerProps} />;
    }
  };

  return (
    <ViewWrapper flex={{ gap: 1 }}>
      {renderViewer()}
      <BackdropLoading open={isTreeFetching} />
    </ViewWrapper>
  );
}

export default FileViewer;

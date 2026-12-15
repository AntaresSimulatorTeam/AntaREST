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

import UploadFileButton from "@/components/buttons/UploadFileButton";
import ConfirmationDialog from "@/components/dialogs/ConfirmationDialog";
import { isTreeItemFolder, type TreeItemInfo } from "@/components/FileExplorer/utils";
import useConfirm from "@/hooks/useConfirm";
import type { Study } from "@/services/api/studies/types";
import { getFileExtension } from "@/utils/fileUtils";
import CreateNewFolderIcon from "@mui/icons-material/CreateNewFolder";
import { Button } from "@mui/material";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import useCreateOrReplaceUserResourceFile from "../-hooks/useCreateOrReplaceUserResourceFile";
import CreateFolderDialog from "./CreateFolderDialog";

interface Props {
  studyId: Study["id"];
  item: TreeItemInfo;
}

function UserResourceActions({ studyId, item }: Props) {
  const { t } = useTranslation();
  // Refreshes the tree and the file content
  const { mutateAsync: createOrReplaceFile } = useCreateOrReplaceUserResourceFile({ studyId });
  const replaceAction = useConfirm();
  const [openCreateFolderDialog, setOpenCreateFolderDialog] = useState(false);
  const folder = isTreeItemFolder(item.data) ? item.data : null;

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleValidateFolderUpload = (file: File) => {
    if (!folder) {
      return;
    }

    if (folder.directories.some((directory) => directory.name === file.name)) {
      throw new Error(t("study.fileExplorer.folder.upload.error.replaceFolder"));
    }

    if (folder.files.includes(file.name)) {
      return replaceAction.showConfirm();
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (item.type === "image") {
    return null;
  }

  if (!folder) {
    const extension = getFileExtension(item.path);

    return (
      <UploadFileButton
        upload={createOrReplaceFile}
        path={item.path}
        accept={
          item.type === "json"
            ? { "application/json": [".json"] }
            : item.type === "text"
              ? { "*/*": [`.${extension}`] }
              : undefined
        }
      />
    );
  }

  return (
    <>
      <Button
        variant="contained"
        size="small"
        onClick={() => setOpenCreateFolderDialog(true)}
        startIcon={<CreateNewFolderIcon />}
      >
        {t("study.fileExplorer.folder.new")}
      </Button>
      <UploadFileButton
        upload={createOrReplaceFile}
        path={(file) => (item.path ? `${item.path}/${file.name}` : file.name)}
        validate={handleValidateFolderUpload}
      />
      <CreateFolderDialog
        open={openCreateFolderDialog}
        onCancel={() => setOpenCreateFolderDialog(false)}
        studyId={studyId}
        currentPath={item.path}
        currentFolder={folder}
      />
      {/* Confirm file replacement */}
      <ConfirmationDialog
        title={t("study.fileExplorer.folder.upload.replaceFileConfirm.title")}
        confirmButtonText={t("global.replace")}
        cancelButtonText={t("global.cancel")}
        maxWidth="xs"
        open={replaceAction.isPending}
        onConfirm={replaceAction.yes}
        onCancel={replaceAction.no}
      >
        {t("study.fileExplorer.folder.upload.replaceFileConfirm.message")}
      </ConfirmationDialog>
    </>
  );
}

export default UserResourceActions;

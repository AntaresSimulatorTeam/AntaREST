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

import FormDialog from "@/components/dialogs/FormDialog";
import { getTreeItem, isTreeItemFolder } from "@/components/FileExplorer/utils";
import CheckBoxFE from "@/components/fieldEditors/CheckBoxFE";
import Fieldset from "@/components/Fieldset";
import type { SubmitHandlerPlus } from "@/components/Form/types";
import StudyPathFE from "@/routes/-shared/components/studies/StudyPathFE";
import type { FolderTree } from "@/services/api/files/types";
import type { StudyMetadata } from "@/types/types";
import CreateNewFolderIcon from "@mui/icons-material/CreateNewFolder";
import { useNavigate } from "@tanstack/react-router";
import { useTranslation } from "react-i18next";
import useCreateUserResourceFolder from "../-hooks/useCreateUserResourceFolder";

interface Props {
  open: boolean;
  onCancel: VoidFunction;
  studyId: StudyMetadata["id"];
  currentPath: string;
  /** Content of the current folder, used to reject existing paths. */
  currentFolder: FolderTree;
}

const defaultValues = { folder: "", openFolder: false };

type DefaultValues = typeof defaultValues;

function CreateFolderDialog({ open, onCancel, studyId, currentPath, currentFolder }: Props) {
  const { t } = useTranslation();
  const { mutateAsync: createFolder } = useCreateUserResourceFolder({ studyId });
  const navigate = useNavigate();

  ////////////////////////////////////////////////////////////////
  // Utils
  ////////////////////////////////////////////////////////////////

  const toPath = (folder: string) => (currentPath ? `${currentPath}/${folder}` : folder);

  const validateFolderPath = (folder: string) => {
    const segments = folder.replace(/\/$/, "").split("/");

    // The server resolves dot segments, which would bypass the checks below
    if (segments.some((segment) => segment === "." || segment === "..")) {
      return t("form.field.path.invalid");
    }

    // Check each level, since a file cannot contain a folder
    for (let i = 1; i <= segments.length; i++) {
      const item = getTreeItem(segments.slice(0, i), currentFolder);

      if (item !== undefined && !isTreeItemFolder(item)) {
        return t("study.fileExplorer.folder.new.error.fileExists");
      }

      if (item !== undefined && i === segments.length) {
        return t("study.fileExplorer.folder.new.error.folderExists");
      }
    }

    return true;
  };

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleSubmit = ({ values: { folder } }: SubmitHandlerPlus<DefaultValues>) => {
    // Resolves once the tree is reloaded, so the new folder can be opened
    return createFolder({ path: toPath(folder) });
  };

  const handleSubmitSuccessful = ({
    values: { folder, openFolder },
  }: SubmitHandlerPlus<DefaultValues>) => {
    onCancel();

    if (openFolder) {
      navigate({
        to: "/studies/$studyId/explore/user-resources",
        params: { studyId },
        search: { path: toPath(folder) },
      });
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <FormDialog
      open={open}
      title={t("study.fileExplorer.folder.new")}
      titleIcon={CreateNewFolderIcon}
      config={{ defaultValues }}
      onCancel={onCancel}
      submitButtonText={t("global.create")}
      submitButtonIcon={null}
      onSubmit={handleSubmit}
      onSubmitSuccessful={handleSubmitSuccessful}
    >
      {({ control }) => (
        <Fieldset fullFieldWidth>
          <StudyPathFE
            name="folder"
            control={control}
            rules={{ required: t("form.field.required"), validate: validateFolderPath }}
            helperText={t("study.fileExplorer.folder.new.name.helper")}
            disableAdornment
          />
          <CheckBoxFE
            label={t("study.fileExplorer.folder.new.openDirectory")}
            name="openFolder"
            control={control}
          />
        </Fieldset>
      )}
    </FormDialog>
  );
}

export default CreateFolderDialog;

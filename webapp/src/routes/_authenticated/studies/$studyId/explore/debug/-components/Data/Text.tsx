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

import DownloadButton from "@/components/buttons/DownloadButton";
import UploadFileButton from "@/components/buttons/UploadFileButton";
import EmptyView from "@/components/page/EmptyView";
import UsePromiseCond from "@/components/utils/UsePromiseCond";
import useEnqueueErrorSnackbar from "@/hooks/useEnqueueErrorSnackbar";
import usePromiseWithSnackbarError from "@/hooks/usePromiseWithSnackbarError";
import { getRawFile } from "@/services/api/studies/raw";
import { downloadFile, getFileExtension } from "@/utils/fileUtils";
import { toError } from "@/utils/fnUtils";
import GridOffIcon from "@mui/icons-material/GridOff";
import { Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import { type DataCompProps } from "../../-utils";
import { Filename, Menubar } from "./styles";

function Text({ studyId, filePath, filename, canEdit }: DataCompProps) {
  const { t } = useTranslation();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();

  const response = usePromiseWithSnackbarError(
    async () => {
      const file = await getRawFile({ studyId, path: filePath });
      return { file, fileContent: await file.text() };
    },
    {
      errorMessage: t("studies.error.retrieveData"),
      deps: [studyId, filePath],
    },
  );

  const extension = getFileExtension(filename);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleUploadSuccessful = () => {
    response.reload().catch((error) => {
      enqueueErrorSnackbar(t("query.error.refetch"), toError(error));
    });
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <UsePromiseCond
      response={response}
      ifFulfilled={({ file, fileContent }) => (
        <>
          <Menubar>
            <Filename>{filename}</Filename>
            {canEdit && (
              <UploadFileButton
                studyId={studyId}
                studyStorageMode="filesystem"
                path={filePath}
                accept={{ "text/plain": [extension ? `.${extension}` : ".txt"] }}
                onUploadSuccessful={handleUploadSuccessful}
              />
            )}
            <DownloadButton onClick={() => downloadFile(file, file.name)} />
          </Menubar>
          {!fileContent.trim() ? (
            <EmptyView icon={GridOffIcon} title={t("global.noData")} />
          ) : (
            <Typography
              component="pre"
              variant="body2"
              sx={{
                p: 2,
                overflow: "auto",
                borderRadius: 1,
                bgcolor: "background.paper",
                fontFamily: "monospace",
                lineHeight: 1.5,
              }}
            >
              {fileContent}
            </Typography>
          )}
        </>
      )}
    />
  );
}

export default Text;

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

import ConfirmationDialog from "@/components/dialogs/ConfirmationDialog";
import useStudy from "@/routes/_authenticated/studies/$studyId/-hooks/useStudy";
import DeleteIcon from "@mui/icons-material/Delete";
import { Box, Button, IconButton, Tooltip, Typography } from "@mui/material";
import type { AxiosError } from "axios";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import useEnqueueErrorSnackbar from "../../../../../../../../../hooks/useEnqueueErrorSnackbar";
import {
  deleteStudyMapLink,
  deleteStudyMapNode,
  type StudyMapLink,
  type StudyMapNode,
} from "../../../../../../../../../redux/ducks/studyMaps";
import {
  setCurrentArea,
  setCurrentLink,
} from "../../../../../../../../../redux/ducks/studySyntheses";
import useAppDispatch from "../../../../../../../../../redux/hooks/useAppDispatch";

interface Props {
  currentLink?: StudyMapLink;
  currentArea?: StudyMapNode | undefined;
}

function DeleteAreaDialog(props: Props) {
  const { currentLink, currentArea } = props;
  const [t] = useTranslation();
  const study = useStudy();
  const dispatch = useAppDispatch();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();
  const [openConfirmationModal, setOpenConfirmationModal] = useState(false);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleDelete = async () => {
    setOpenConfirmationModal(false);

    // Delete node
    if (currentArea && !currentLink) {
      try {
        await dispatch(deleteStudyMapNode({ studyId: study.id, nodeId: currentArea.id })).unwrap();
        dispatch(setCurrentArea(""));
      } catch (e) {
        enqueueErrorSnackbar(t("study.error.deleteAreaOrLink"), e as AxiosError);
      }
    }
    // Delete link
    if (currentLink && !currentArea) {
      try {
        await dispatch(deleteStudyMapLink({ studyId: study.id, linkId: currentLink.id })).unwrap();
        dispatch(setCurrentLink(""));
      } catch (e) {
        enqueueErrorSnackbar(t("study.error.deleteAreaOrLink"), e as AxiosError);
      }
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <Box
        sx={{
          width: "90%",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <Button
          color="primary"
          onClick={() => {
            dispatch(setCurrentArea(""));
            dispatch(setCurrentLink(""));
          }}
        >
          {t("button.back")}
        </Button>
        <Tooltip title={t("global.delete")}>
          <IconButton color="error" onClick={() => setOpenConfirmationModal(true)}>
            <DeleteIcon />
          </IconButton>
        </Tooltip>
      </Box>
      {openConfirmationModal && (
        <ConfirmationDialog
          onCancel={() => setOpenConfirmationModal(false)}
          onConfirm={handleDelete}
          alert="warning"
          open
        >
          <Typography sx={{ p: 3 }}>
            {currentArea && t("study.question.deleteArea", { areaName: currentArea.id })}
            {currentLink && t("study.question.deleteLink", { linkName: currentLink.id })}
          </Typography>
        </ConfirmationDialog>
      )}
    </>
  );
}

export default DeleteAreaDialog;

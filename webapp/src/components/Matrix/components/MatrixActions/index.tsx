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

import DownloadMatrixButton from "@/components/buttons/DownloadMatrixButton";
import SplitButton, { type SplitButtonProps } from "@/components/buttons/SplitButton";
import FileUploadIcon from "@mui/icons-material/FileUpload";
import RedoIcon from "@mui/icons-material/Redo";
import SaveIcon from "@mui/icons-material/Save";
import UndoIcon from "@mui/icons-material/Undo";
import { Button, Divider, IconButton, Tooltip } from "@mui/material";
import { useTranslation } from "react-i18next";
import { useMatrixContext } from "../../context/MatrixContext";
import type { DateTimes, TimeFrequencyType } from "../../shared/types";
import MatrixFilter from "../MatrixFilter";
import MatrixResize from "../MatrixResize";
import { actionDividerSx } from "../styles";

interface MatrixActionsProps {
  studyId: string;
  path: string;
  onImport: SplitButtonProps["onClick"];
  onSave: VoidFunction;
  disabled: boolean;
  dateTime: DateTimes;
  isTimeSeries: boolean;
  timeFrequency?: TimeFrequencyType;
  onMatrixUpdated: VoidFunction;
  canImport?: boolean;
  enableFilters?: boolean;
  filterKey?: string;
  enableResize?: boolean;
  readOnly?: boolean;
}

function MatrixActions({
  studyId,
  path,
  onImport,
  onSave,
  disabled,
  dateTime,
  isTimeSeries,
  timeFrequency,
  canImport = false,
  enableFilters = false,
  filterKey,
  enableResize = false,
  readOnly = false,
}: MatrixActionsProps) {
  const { t } = useTranslation();
  const { isSubmitting, updateCount, undo, redo, canUndo, canRedo, isDirty } = useMatrixContext();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <Tooltip title={t("global.undo")}>
        <span>
          <IconButton onClick={undo} disabled={isSubmitting || !canUndo}>
            <UndoIcon fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
      <Tooltip title={t("global.redo")}>
        <span>
          <IconButton onClick={redo} disabled={isSubmitting || !canRedo}>
            <RedoIcon fontSize="small" />
          </IconButton>
        </span>
      </Tooltip>
      <Tooltip title={t("global.save")}>
        <span>
          <Button
            aria-label={t("global.save")}
            onClick={onSave}
            loading={isSubmitting}
            loadingPosition="start"
            startIcon={<SaveIcon />}
            variant="contained"
            disabled={!isDirty}
          >
            ({updateCount})
          </Button>
        </span>
      </Tooltip>
      <Divider sx={actionDividerSx} orientation="vertical" flexItem />
      {(enableResize || enableFilters) && (
        <>
          {enableResize && !readOnly && <MatrixResize />}
          {enableFilters && (
            <MatrixFilter
              persistence={filterKey ? { studyId, key: filterKey } : undefined}
              rowDates={dateTime.values}
              isTimeSeries={isTimeSeries}
              timeFrequency={timeFrequency}
              readOnly={readOnly}
            />
          )}
          <Divider sx={actionDividerSx} orientation="vertical" flexItem />
        </>
      )}
      <SplitButton
        options={[t("global.import.fromFile"), t("global.import.fromDatabase")]}
        onClick={onImport}
        ButtonProps={{
          startIcon: <FileUploadIcon />,
        }}
        disabled={isSubmitting || !canImport}
      >
        {t("global.import")}
      </SplitButton>
      <DownloadMatrixButton studyId={studyId} path={path} disabled={disabled || isSubmitting} />
    </>
  );
}

export default MatrixActions;

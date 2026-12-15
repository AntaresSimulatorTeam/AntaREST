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

import useEnqueueErrorSnackbar from "@/hooks/useEnqueueErrorSnackbar";
import useFormBlocker from "@/hooks/useFormBlocker";
import { toError } from "@/utils/fnUtils";
import { InputBase } from "@mui/material";
import { useSnackbar } from "notistack";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { useUpdateEffect } from "react-use";
import type { FileExplorerHandlers } from "../../types";
import ContentStatus from "../ContentStatus";
import SaveButton from "../SaveButton";
import type { ViewerProps } from "../types";
import useFileText from "../useFileText";
import ViewerHeader from "../ViewerHeader";
import { textContentSx } from "./styles";

function EditableTextViewer({
  item,
  contentQueryOptions,
  actions,
  onSaveFile,
  onDownload,
}: ViewerProps & Required<Pick<FileExplorerHandlers, "onSaveFile">>) {
  const { t } = useTranslation();
  const { enqueueSnackbar } = useSnackbar();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();
  const { query, text } = useFileText(contentQueryOptions);
  // `null` while the text is not edited
  const [draft, setDraft] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const isDirty = draft !== null && draft !== text;

  // Show the new content after a save or an upload
  useUpdateEffect(() => {
    setDraft(null);
  }, [text]);

  useFormBlocker({ isDirty, isSubmitting: isSaving });

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleSave = async () => {
    if (draft === null) {
      return;
    }

    setIsSaving(true);

    try {
      await onSaveFile(
        item,
        new File([draft], item.name, { type: query.data?.type || "text/plain" }),
      );
      setDraft(null);
      enqueueSnackbar(t("studies.success.saveData"), { variant: "success" });
    } catch (error) {
      enqueueErrorSnackbar(t("studies.error.saveData"), toError(error));
    } finally {
      setIsSaving(false);
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <>
      <ViewerHeader name={item.name} onDownload={onDownload}>
        <SaveButton
          isDirty={isDirty}
          isSaving={isSaving}
          onClick={handleSave}
          divider={!!actions}
        />
        {actions}
      </ViewerHeader>
      {text === undefined ? (
        <ContentStatus query={query} />
      ) : (
        <InputBase
          value={draft ?? text}
          onChange={(event) => setDraft(event.target.value)}
          disabled={isSaving}
          multiline
          fullWidth
          slotProps={{ input: { "aria-label": item.name, spellCheck: false } }}
          sx={{ ...textContentSx, alignItems: "flex-start" }}
        />
      )}
    </>
  );
}

export default EditableTextViewer;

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

import JSONEditor, {
  type JSONApi,
  type JSONEditorProps,
  type JSONState,
} from "@/components/JSONEditor";
import useFormBlocker from "@/hooks/useFormBlocker";
import { useSnackbar } from "notistack";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { useUpdateEffect } from "react-use";
import type { FileExplorerHandlers } from "../../types";
import SaveButton from "../SaveButton";
import type { ViewerProps } from "../types";
import ViewerHeader from "../ViewerHeader";
import { editorSx } from "./styles";
import useJsonContent from "./useJsonContent";

function EditableJsonViewer(
  props: ViewerProps & Required<Pick<FileExplorerHandlers, "onSaveFile">>,
) {
  const { item, actions, onSaveFile, onDownload } = props;
  const { t } = useTranslation();
  const { enqueueSnackbar } = useSnackbar();
  const jsonApiRef = useRef<JSONApi>(null);
  const [isDirty, setIsDirty] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const content = useJsonContent(props);
  const json = "value" in content ? content.value : undefined;

  // A new content (e.g. after a save or an upload) remounts the editor,
  // which does not report its initial clean state
  useUpdateEffect(() => {
    setIsDirty(false);
  }, [json]);

  useFormBlocker({ isDirty, isSubmitting: isSaving });

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  // The saving state is handled here, since refreshing the content can unmount the editor
  // before it reports the end of the save
  const handleSave: JSONEditorProps["onSave"] = async (value) => {
    setIsSaving(true);

    try {
      await onSaveFile(
        item,
        new File([JSON.stringify(value)], item.name, { type: "application/json" }),
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleSaveSuccessful: JSONEditorProps["onSaveSuccessful"] = () => {
    enqueueSnackbar(t("studies.success.saveData"), { variant: "success" });
    setIsDirty(false);
  };

  const handleStateChange = (state: JSONState) => {
    setIsDirty(state.isDirty);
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
          onClick={() => jsonApiRef.current?.save()}
          divider={!!actions}
        />
        {actions}
      </ViewerHeader>
      {content.status ?? (
        <JSONEditor
          json={json}
          modes={["tree", "code"]}
          enableSort={false}
          enableTransform={false}
          onSave={handleSave}
          onSaveSuccessful={handleSaveSuccessful}
          sx={editorSx}
          hideSaveButton
          apiRef={jsonApiRef}
          onStateChange={handleStateChange}
        />
      )}
    </>
  );
}

export default EditableJsonViewer;

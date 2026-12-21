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

import JSONEditor from "@/components/JSONEditor";
import useJsonContent from "../hooks/useJsonContent";
import type { ViewerProps } from "../types";
import ViewerHeader from "../ViewerHeader";
import { editorSx } from "./styles";

function ReadOnlyJsonViewer({ item, contentQueryOptions, actions, onDownload }: ViewerProps) {
  const content = useJsonContent(contentQueryOptions);

  return (
    <>
      <ViewerHeader name={item.name} onDownload={onDownload}>
        {actions}
      </ViewerHeader>
      {content.status ?? (
        <JSONEditor
          json={content.value}
          mode="view"
          modes={["view", "preview"]}
          enableSort={false}
          enableTransform={false}
          sx={editorSx}
          hideSaveButton
        />
      )}
    </>
  );
}

export default ReadOnlyJsonViewer;

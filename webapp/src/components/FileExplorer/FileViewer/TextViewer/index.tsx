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

import type { ViewerProps } from "../types";
import EditableTextViewer from "./EditableTextViewer";
import ReadOnlyTextViewer from "./ReadOnlyTextViewer";

function TextViewer({ onSaveFile, ...props }: ViewerProps) {
  return onSaveFile ? (
    <EditableTextViewer {...props} onSaveFile={onSaveFile} />
  ) : (
    <ReadOnlyTextViewer {...props} />
  );
}

export default TextViewer;

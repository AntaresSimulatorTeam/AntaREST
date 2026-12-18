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

import EmptyView from "@/components/page/EmptyView";
import { useTranslation } from "react-i18next";
import { getTreeItemIcon } from "../utils";
import type { ViewerProps } from "./types";
import ViewerHeader from "./ViewerHeader";

// The content is only read when downloaded
function UnsupportedViewer({ item, actions, onDownload }: ViewerProps) {
  const { t } = useTranslation();

  return (
    <>
      <ViewerHeader name={item.name} onDownload={onDownload}>
        {actions}
      </ViewerHeader>
      <EmptyView
        icon={getTreeItemIcon("unsupported")}
        title={t("study.fileExplorer.file.unsupported")}
      />
    </>
  );
}

export default UnsupportedViewer;

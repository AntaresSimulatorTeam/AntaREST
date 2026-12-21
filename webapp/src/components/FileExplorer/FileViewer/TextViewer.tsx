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
import GridOffIcon from "@mui/icons-material/GridOff";
import { Typography } from "@mui/material";
import { useTranslation } from "react-i18next";
import ContentStatus from "./ContentStatus";
import useFileText from "./hooks/useFileText";
import type { ViewerProps } from "./types";
import ViewerHeader from "./ViewerHeader";

function TextViewer({ item, contentQueryOptions, actions, onDownload }: ViewerProps) {
  const { t } = useTranslation();
  const { query, text } = useFileText(contentQueryOptions);

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  const renderContent = () => {
    if (text === undefined) {
      return <ContentStatus query={query} />;
    }

    if (!text.trim()) {
      return <EmptyView icon={GridOffIcon} title={t("global.noData")} />;
    }

    return (
      <Typography
        component="pre"
        variant="body2"
        sx={{
          p: 2,
          minHeight: 0,
          overflow: "auto",
          flex: 1,
          borderRadius: 1,
          bgcolor: "background.paper",
          color: "text.primary",
          fontFamily: "monospace",
          fontSize: "body2.fontSize",
          lineHeight: 1.5,
          whiteSpace: "pre",
        }}
      >
        <code>{text}</code>
      </Typography>
    );
  };

  return (
    <>
      <ViewerHeader name={item.name} onDownload={onDownload}>
        {actions}
      </ViewerHeader>
      {renderContent()}
    </>
  );
}

export default TextViewer;

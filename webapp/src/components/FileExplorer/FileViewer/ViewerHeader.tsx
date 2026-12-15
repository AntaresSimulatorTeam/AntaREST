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
import { Box } from "@mui/material";

interface Props {
  name: string;
  children?: React.ReactNode;
  onDownload?: () => Promise<void>;
}

function ViewerHeader({ name, children, onDownload }: Props) {
  return (
    <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
      {/* A plain `div` (not `Typography`) inherits the line height of its container,
          which gives the folder view's `ListSubheader` its vertical spacing */}
      <Box
        title={name}
        sx={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis", color: "text.secondary" }}
      >
        {name}
      </Box>
      {children}
      {onDownload && <DownloadButton onClick={onDownload} />}
    </Box>
  );
}

export default ViewerHeader;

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

import { Stack } from "@mui/material";
import { toolbarStyles } from "./styles";

interface Props {
  selectors: React.ReactNode;
  children?: React.ReactNode;
}

function OutputToolbar({ selectors, children }: Props) {
  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Stack spacing={1} sx={toolbarStyles.root}>
      {selectors}
      {children && (
        <Stack spacing={1} sx={toolbarStyles.actions}>
          {children}
        </Stack>
      )}
    </Stack>
  );
}

export default OutputToolbar;

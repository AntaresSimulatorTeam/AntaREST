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
import SearchOffIcon from "@mui/icons-material/SearchOff";
import { Box, Button } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props {
  title: string;
  onReset: VoidFunction;
}

function NoMatchingColumns({ title, onReset }: Props) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Box
      sx={{ height: 1, overflowY: "auto", "& .MuiSvgIcon-root": { flexShrink: 1, minHeight: 0 } }}
    >
      <EmptyView
        title={title}
        icon={SearchOffIcon}
        primaryActions={<Button onClick={onReset}>{t("matrix.filter.resetFilters")}</Button>}
      />
    </Box>
  );
}

export default NoMatchingColumns;

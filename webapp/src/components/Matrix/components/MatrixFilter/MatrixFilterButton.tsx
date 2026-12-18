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

import { compactIconButtonSx } from "@/components/styles";
import FilterListIcon from "@mui/icons-material/FilterList";
import { Badge, IconButton, Tooltip } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props {
  active?: boolean;
  disabled?: boolean;
  onClick?: VoidFunction;
  size?: "small" | "medium";
}

function MatrixFilterButton({ active, disabled, onClick, size = "small" }: Props) {
  const { t } = useTranslation();
  const label = t("matrix.filter.filterData");

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Tooltip title={disabled ? "" : label}>
      <IconButton
        aria-label={label}
        aria-description={active ? t("matrix.filter.active") : undefined}
        disabled={disabled}
        onClick={onClick}
        sx={size === "small" ? compactIconButtonSx : undefined}
      >
        <Badge color="primary" variant="dot" invisible={!active}>
          <FilterListIcon />
        </Badge>
      </IconButton>
    </Tooltip>
  );
}

export default MatrixFilterButton;

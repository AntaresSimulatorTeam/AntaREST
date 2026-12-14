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

import CheckBoxFE from "@/components/fieldEditors/CheckBoxFE";
import { FormGroup } from "@mui/material";
import { useTranslation } from "react-i18next";

interface Props<T extends string> {
  options: T[];
  value: T[];
  onChange: (value: T[]) => void;
}

function OutputStatisticsFilter<T extends string>({ options, value, onChange }: Props<T>) {
  const { t } = useTranslation();

  // Clearing the last statistic shows all columns in both viewers.
  const selected = value.length ? value : options;

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <FormGroup
      row
      role="group"
      aria-label={t("study.outputs.statistics")}
      sx={{
        flexWrap: "nowrap",
        mt: -1,
        "& .MuiFormControlLabel-root": {
          m: 0,
          minWidth: 32,
          px: 0.5,
          pb: 0.5,
          borderRadius: 1,
          "&:hover": { bgcolor: "action.hover" },
          "&:has(.Mui-focusVisible)": {
            outline: "2px solid",
            outlineColor: "primary.main",
            outlineOffset: -1,
          },
        },
        "& .MuiFormControlLabel-label": {
          typography: "caption",
          lineHeight: "16px",
          color: "text.secondary",
        },
        "& .MuiCheckbox-root": { p: 0 },
      }}
    >
      {options.map((stat) => (
        <CheckBoxFE
          key={stat}
          label={stat}
          labelPlacement="top"
          value={selected.includes(stat)}
          size="small"
          onChange={(_, checked) =>
            onChange(checked ? [...selected, stat] : selected.filter((item) => item !== stat))
          }
        />
      ))}
    </FormGroup>
  );
}

export default OutputStatisticsFilter;

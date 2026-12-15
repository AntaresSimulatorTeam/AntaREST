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
  options: readonly T[];
  value: readonly T[];
  onChange: (value: T[]) => void;
}

function OutputStatisticsFilter<T extends string>({ options, value, onChange }: Props<T>) {
  const { t } = useTranslation();

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <FormGroup
      row
      role="group"
      aria-label={t("study.outputs.statistics")}
      sx={{
        maxWidth: 1,
        mt: -1,
        "& .MuiFormControlLabel-root": {
          m: 0,
          minWidth: 24,
          px: 0.25,
          pb: 1,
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
        "& .MuiSvgIcon-root": { fontSize: "body2.fontSize" },
      }}
    >
      {options.map((stat) => (
        <CheckBoxFE
          key={stat}
          label={stat}
          labelPlacement="top"
          value={value.includes(stat)}
          size="extra-small"
          onChange={(_, checked) =>
            onChange(checked ? [...value, stat] : value.filter((item) => item !== stat))
          }
        />
      ))}
    </FormGroup>
  );
}

export default OutputStatisticsFilter;

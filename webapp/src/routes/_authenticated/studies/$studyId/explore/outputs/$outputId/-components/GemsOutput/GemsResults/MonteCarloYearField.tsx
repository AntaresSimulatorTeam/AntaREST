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

import NumberFE from "@/components/fieldEditors/NumberFE";
import { Button, Stack } from "@mui/material";
import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { resultSelectorStyles } from "./styles";

interface Props {
  year: number;
  nbYears: number;
  onChange: (year: number) => void;
}

function MonteCarloYearField({ year, nbYears, onChange }: Props) {
  const { t } = useTranslation();
  const inputRef = useRef<HTMLInputElement>(null);

  // Back and Forward can change the year while the field is focused. The parent
  // keys this field by the committed selection so navigation also resets the draft.
  const [draftYear, setDraftYear] = useState<number | null>(year);
  const isValid =
    draftYear !== null && Number.isInteger(draftYear) && draftYear >= 1 && draftYear <= nbYears;
  const canApply = isValid && draftYear !== year;

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleChange() {
    if (canApply) {
      onChange(draftYear);
    }
  }

  function handleBlur() {
    const input = inputRef.current;

    if (!isValid && input) {
      input.value = String(year);
      setDraftYear(year);
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Stack spacing={0.5}>
      <NumberFE
        inputRef={inputRef}
        label={t("study.outputs.gems.mcYear")}
        defaultValue={year}
        size="extra-small"
        slotProps={{ htmlInput: { min: 1, max: nbYears, step: 1 } }}
        sx={resultSelectorStyles.year}
        onValueChange={setDraftYear}
        onBlur={handleBlur}
        onKeyDown={({ key }) => {
          if (key === "Enter") {
            inputRef.current?.blur();
            handleChange();
          }
        }}
      />
      <Button size="extra-small" variant="outlined" disabled={!canApply} onClick={handleChange}>
        {t("global.apply")}
      </Button>
    </Stack>
  );
}

export default MonteCarloYearField;

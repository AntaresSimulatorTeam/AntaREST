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
import { useRef } from "react";
import { useTranslation } from "react-i18next";

interface Props {
  year: number;
  nbYears: number;
  onChange: (year: number) => void;
}

function MonteCarloYearField({ year, nbYears, onChange }: Props) {
  const { t } = useTranslation();
  const inputRef = useRef<HTMLInputElement>(null);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleBlur() {
    const input = inputRef.current;

    if (!input) {
      return;
    }

    if (!input.validity.valid || !input.value) {
      input.value = String(year);
      return;
    }

    if (input.valueAsNumber !== year) {
      onChange(input.valueAsNumber);
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <NumberFE
      inputRef={inputRef}
      label={t("study.outputs.gems.mcYear")}
      defaultValue={year}
      size="extra-small"
      slotProps={{ htmlInput: { min: 1, max: nbYears, step: 1 } }}
      sx={{ width: 144 }}
      onBlur={handleBlur}
      onKeyDown={({ key }) => {
        if (key === "Enter") {
          inputRef.current?.blur();
        }
      }}
    />
  );
}

export default MonteCarloYearField;

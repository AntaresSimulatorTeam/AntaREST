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

import useDebounce from "@/hooks/useDebounce";
import { TextField, type TextFieldProps } from "@mui/material";
import { useLayoutEffect, useState } from "react";

interface Props extends Pick<TextFieldProps, "label" | "sx"> {
  year: number;
  nbYears: number;
  onChange: (year: number) => void;
  /** While a valid edit is pending, the visible matrix still belongs to the previous year. */
  onPendingChange?: (pending: boolean) => void;
}

function MonteCarloYearField({ year, nbYears, onChange, onPendingChange, label, sx }: Props) {
  // NumberFE only accepts numbers. A text draft lets the user clear the field mid-edit.
  const [draft, setDraft] = useState(String(year));
  const commitYear = useDebounce(onChange, 500);

  // Back/Forward or a refreshed year range can invalidate a pending edit.
  // Keep the focused input and leave its caret alone when our own edit is accepted.
  useLayoutEffect(() => {
    setDraft((current) => (Number(current) === year ? current : String(year)));

    return () => {
      commitYear.cancel();
      onPendingChange?.(false);
    };
  }, [year, nbYears, commitYear, onPendingChange]);

  function isValidYear(value: number) {
    return Number.isInteger(value) && value >= 1 && value <= nbYears;
  }

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleChange: TextFieldProps["onChange"] = ({ target: { value } }) => {
    const nextYear = Number(value);
    const pending = isValidYear(nextYear) && nextYear !== year;

    setDraft(value);
    onPendingChange?.(pending);

    if (pending) {
      commitYear(nextYear);
    } else {
      commitYear.cancel();
    }
  };

  function restoreInvalidYear() {
    // Clamping an out-of-range entry would load a different simulation year.
    if (!isValidYear(Number(draft))) {
      setDraft(String(year));
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <TextField
      type="number"
      label={label}
      value={draft}
      size="extra-small"
      slotProps={{ htmlInput: { min: 1, max: nbYears, step: 1 } }}
      sx={sx}
      onChange={handleChange}
      onBlur={restoreInvalidYear}
      onKeyDown={({ key }) => {
        // Flushing every blur would add a year to history when clicking another location.
        if (key === "Enter" || key === "Tab") {
          commitYear.flush();
          restoreInvalidYear();
        }
      }}
    />
  );
}

export default MonteCarloYearField;

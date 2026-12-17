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

import NumberFE, { type NumberFEProps } from "@/components/fieldEditors/NumberFE";
import useDebounce from "@/hooks/useDebounce";
import { useLayoutEffect, useRef } from "react";

interface Props extends Pick<NumberFEProps, "label" | "sx"> {
  year: number;
  nbYears: number;
  onChange: (year: number) => void;
  /** While a valid edit is pending, the visible matrix still belongs to the previous year. */
  onPendingChange?: (pending: boolean) => void;
}

function MonteCarloYearField({ year, nbYears, onChange, onPendingChange, label, sx }: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const commitYear = useDebounce(onChange, 500);

  // Back/Forward or a refreshed year range can invalidate a pending edit.
  // Keep the focused input and leave its caret alone when our own edit is accepted.
  useLayoutEffect(() => {
    const input = inputRef.current;

    if (input && input.valueAsNumber !== year) {
      input.value = String(year);
    }

    return () => {
      commitYear.cancel();
      onPendingChange?.(false);
    };
  }, [year, nbYears, commitYear, onPendingChange]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleChange(value: number | null) {
    const pending = value !== null && value !== year && !!inputRef.current?.validity.valid;
    onPendingChange?.(pending);

    if (pending) {
      commitYear(value);
    } else {
      commitYear.cancel();
    }
  }

  function restoreInvalidYear() {
    const input = inputRef.current;

    // Clamping an out-of-range entry would load a different simulation year.
    if (input && (!input.value || !input.validity.valid)) {
      input.value = String(year);
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <NumberFE
      inputRef={inputRef}
      label={label}
      defaultValue={year}
      size="extra-small"
      slotProps={{ htmlInput: { min: 1, max: nbYears, step: 1 } }}
      sx={sx}
      onValueChange={handleChange}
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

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

import SearchMultipleFE from "@/components/fieldEditors/SearchMultipleFE";
import { compactIconButtonSx } from "@/components/styles";
import SearchIcon from "@mui/icons-material/Search";
import { Box, ClickAwayListener, IconButton, Tooltip } from "@mui/material";
import { useRef, useState } from "react";
import { columnSearchStyles } from "./styles";

interface Props {
  label: string;
  tooltip: string;
  value: string[];
  inputValue: string;
  onSearchValuesChange: (values: string[]) => void;
  onInputValueChange: (value: string) => void;
}

function focusInput(input: HTMLInputElement | null) {
  input?.focus();
}

function OutputColumnSearch({ label, tooltip, value, inputValue, ...handlers }: Props) {
  const buttonRef = useRef<HTMLButtonElement>(null);
  const [expanded, setExpanded] = useState(false);
  const isEmpty = !value.length && !inputValue;

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleKeyDown(event: React.KeyboardEvent) {
    if (event.key === "Escape" && isEmpty) {
      setExpanded(false);
      requestAnimationFrame(() => buttonRef.current?.focus());
    } else if (event.key === "Tab") {
      // Let the browser move focus before removing the input.
      requestAnimationFrame(() => setExpanded(false));
    }
  }

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (isEmpty && !expanded) {
    return (
      <Tooltip title={tooltip} describeChild>
        <IconButton
          ref={buttonRef}
          aria-label={label}
          onClick={() => setExpanded(true)}
          sx={compactIconButtonSx}
        >
          <SearchIcon />
        </IconButton>
      </Tooltip>
    );
  }

  return (
    <ClickAwayListener onClickAway={() => setExpanded(false)}>
      <Box sx={columnSearchStyles.container}>
        <SearchMultipleFE
          {...handlers}
          inputRef={expanded ? focusInput : undefined}
          label={isEmpty ? undefined : label}
          placeholder={isEmpty ? label : ""}
          onFocus={() => setExpanded(true)}
          onKeyDown={handleKeyDown}
          value={value}
          inputValue={inputValue}
          size="extra-small"
          sx={columnSearchStyles.field}
        />
      </Box>
    </ClickAwayListener>
  );
}

export default OutputColumnSearch;

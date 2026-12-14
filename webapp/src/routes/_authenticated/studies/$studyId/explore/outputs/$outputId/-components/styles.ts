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

// The menus render in a portal. Size them independently of the compact toolbar
// and allow identifiers without spaces to wrap once the menu reaches its limit.
const menuMaxWidth = "min(560px, 90vw)";

export const outputAutocompleteSlots = {
  popper: {
    style: { width: "max-content" },
    sx: { minWidth: "min(320px, 90vw)", maxWidth: menuMaxWidth },
  },
  listbox: {
    sx: {
      maxHeight: "min(440px, 50vh)",
      "& .MuiAutocomplete-option": { overflowWrap: "anywhere" },
    },
  },
};

export const outputSelectSlots = {
  select: {
    sx: { "& .MuiSelect-select": { fontSize: "body2.fontSize" } },
    MenuProps: {
      slotProps: {
        paper: {
          sx: {
            maxWidth: menuMaxWidth,
            "& .MuiMenuItem-root": { whiteSpace: "normal", overflowWrap: "anywhere" },
          },
        },
      },
    },
  },
};

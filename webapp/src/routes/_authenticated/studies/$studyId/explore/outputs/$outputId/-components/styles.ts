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

import type { SxProps, Theme } from "@mui/material";

export const workspaceStyles = {
  header: {
    px: 1,
    height: 36,
    flexShrink: 0,
    bgcolor: "background.paper",
    borderBottom: 1,
    borderColor: "divider",
  },
  backButton: { color: "text.secondary", whiteSpace: "nowrap" },
  divider: { height: 18 },
  title: { flex: 1, fontWeight: 600 },
  action: { px: 1, py: 0.25, whiteSpace: "nowrap" },
  view: { height: 1 },
} satisfies Record<string, SxProps<Theme>>;

const NAV_MIN_WIDTH = 200;
const NAV_MAX_WIDTH = 432;
const RESULTS_MIN_WIDTH = 800;
const GUTTER_WIDTH = 3;

/** Keep the arrays stable because react-split recreates the panes when the maxSize reference changes. */
export const resultsSplitSizes = {
  minSize: [NAV_MIN_WIDTH, 0],
  maxSize: [NAV_MAX_WIDTH, Infinity],
  gutterSize: GUTTER_WIDTH,
};

export const resultsLayoutStyles = {
  navigation: {
    display: "grid",
    gridTemplateRows: "auto minmax(0, 1fr)",
    gridTemplateColumns: "minmax(0, 1fr)",
    // Split.js restores percentages. Keep the results at 800px when possible,
    // but still let navigation grow to 30% on narrower screens.
    minWidth: `min(${NAV_MIN_WIDTH}px, 40%)`,
    maxWidth: `min(${NAV_MAX_WIDTH}px, max(30%, 100% - ${RESULTS_MIN_WIDTH + GUTTER_WIDTH}px))`,
    bgcolor: "background.paper",
  },
  category: { px: 1, pt: 1.5 },
  item: { px: 1.5, py: 0.25 },
  results: {
    flex: 1,
    minWidth: 0,
    position: "relative",
    display: "flex",
    flexDirection: "column",
    gap: 1,
    p: 1,
    pt: 0.5,
    overflow: "hidden",
  },
} satisfies Record<string, SxProps<Theme>>;

const toolbarRow = { flexWrap: "wrap", maxWidth: 1 } satisfies SxProps<Theme>;

export const toolbarStyles = {
  root: { ...toolbarRow, pt: 1, flexShrink: 0 },
  actions: { ...toolbarRow, ml: "auto", justifyContent: "flex-end" },
} satisfies Record<string, SxProps<Theme>>;

export const columnSearchStyles = {
  container: { minWidth: { xs: 1, sm: 192 }, maxWidth: 1 },
  field: {
    "& .MuiAutocomplete-inputRoot .MuiAutocomplete-input": {
      fieldSizing: "content",
      width: "auto",
    },
  },
} satisfies Record<string, SxProps<Theme>>;

export const statisticsFilterStyles = {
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
} satisfies SxProps<Theme>;

export const noMatchingColumnsStyles = {
  ...workspaceStyles.view,
  overflowY: "auto",
  "& .MuiSvgIcon-root": { flexShrink: 1, minHeight: 0 },
} satisfies SxProps<Theme>;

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

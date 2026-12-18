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

import { flexContentSx } from "@/components/styles";
import type { SxProps, Theme } from "@mui/material";

export const DESIGN_TOKENS = {
  spacing: {
    xs: 0.25,
    sm: 0.5,
    md: 0.75,
    lg: 1,
    xl: 1.5,
  },
  fontSize: {
    xs: "0.6rem",
    sm: "0.65rem",
    md: "0.8rem",
    lg: "1rem",
  },
  borderRadius: {
    sm: "3px",
  },
  zIndex: {
    // Use theme.zIndex.modal + 100 to ensure drawer appears above modal dialogs
    // MUI modal/dialog default is 1300, so this becomes 1400
    drawer: (theme: Theme) => theme.zIndex.modal + 100,
  },
} as const;

export const COMPONENT_DIMENSIONS = {
  drawer: {
    width: 380,
    maxWidth: 380,
    transitionDuration: 200,
  },
  chip: {
    height: 18,
  },
  scrollbar: {
    width: "6px",
  },
} as const;

export const COMPONENT_COLORS = {
  scrollbar: {
    thumb: "rgba(0,0,0,0.2)",
    thumbHover: "rgba(0,0,0,0.3)",
  },
  preview: {
    border: "rgba(33, 150, 243, 0.3)",
    shadow: "rgba(33, 150, 243, 0.2)",
  },
} as const;

export const DRAWER_STYLES = {
  root: { zIndex: DESIGN_TOKENS.zIndex.drawer },
  backdrop: { backgroundColor: "transparent" },
  header: {
    display: "flex",
    justifyContent: "space-between",
    mb: DESIGN_TOKENS.spacing.sm,
    flexShrink: 0,
  },
  actions: { display: "flex", gap: DESIGN_TOKENS.spacing.sm },
  summary: { mb: DESIGN_TOKENS.spacing.sm },
  divider: { mb: DESIGN_TOKENS.spacing.sm, flexShrink: 0 },
  paper: {
    p: DESIGN_TOKENS.spacing.xl,
    width: `${COMPONENT_DIMENSIONS.drawer.width}px`,
    maxWidth: `${COMPONENT_DIMENSIONS.drawer.maxWidth}px`,
    display: "flex",
    flexDirection: "column" as const,
    height: "100vh",
  },
  scrollableContent: {
    ...flexContentSx,
    overflowY: "overlay" as const,
    overflowX: "hidden" as const,
    pr: DESIGN_TOKENS.spacing.sm,
    "&::-webkit-scrollbar": {
      width: COMPONENT_DIMENSIONS.scrollbar.width,
    },
    "&::-webkit-scrollbar-track": {
      background: "transparent",
    },
    "&::-webkit-scrollbar-thumb": {
      background: COMPONENT_COLORS.scrollbar.thumb,
      borderRadius: DESIGN_TOKENS.borderRadius.sm,
      "&:hover": {
        background: COMPONENT_COLORS.scrollbar.thumbHover,
      },
    },
    scrollbarWidth: "thin" as const,
    scrollbarColor: `${COMPONENT_COLORS.scrollbar.thumb} transparent`,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const CHIP_STYLES = {
  base: {
    height: COMPONENT_DIMENSIONS.chip.height,
    fontSize: DESIGN_TOKENS.fontSize.xs,
    "& .MuiChip-label": {
      px: DESIGN_TOKENS.spacing.sm,
    },
  },
  preview: {
    borderColor: "info.main",
    color: "info.main",
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const BUTTON_STYLES = {
  base: {
    fontSize: DESIGN_TOKENS.fontSize.md,
    py: DESIGN_TOKENS.spacing.sm,
  },
  compact: {
    fontSize: DESIGN_TOKENS.fontSize.xs,
    py: DESIGN_TOKENS.spacing.sm,
    px: DESIGN_TOKENS.spacing.lg,
    minHeight: 28,
    height: 28,
  },
  compactIconOnly: {
    fontSize: DESIGN_TOKENS.fontSize.xs,
    py: DESIGN_TOKENS.spacing.sm,
    px: DESIGN_TOKENS.spacing.sm,
    minHeight: 28,
    height: 28,
    minWidth: 28,
    width: 28,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const TYPOGRAPHY_STYLES = {
  title: {
    fontSize: DESIGN_TOKENS.fontSize.lg,
  },
  caption: {
    fontSize: DESIGN_TOKENS.fontSize.sm,
  },
  sectionTitle: {
    fontSize: DESIGN_TOKENS.fontSize.md,
    fontWeight: 500,
  },
  smallCaption: {
    fontSize: DESIGN_TOKENS.fontSize.xs,
  },
  valueDisplay: {
    fontSize: DESIGN_TOKENS.fontSize.md,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const LAYOUT_SPACING = {
  section: {
    marginBottom: DESIGN_TOKENS.spacing.lg,
    flexShrink: 0,
  },
  content: {
    marginTop: DESIGN_TOKENS.spacing.sm,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const FORM_STYLES = {
  formControl: {
    fontSize: DESIGN_TOKENS.fontSize.md,
    "& .MuiInputLabel-root": {
      fontSize: DESIGN_TOKENS.fontSize.md,
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
      maxWidth: "calc(100% - 24px)", // Account for shrink animation
    },
    "& .MuiSelect-select": {
      fontSize: DESIGN_TOKENS.fontSize.md,
    },
    "& .MuiInputBase-input": {
      fontSize: DESIGN_TOKENS.fontSize.md,
    },
  },
  menuItem: {
    fontSize: DESIGN_TOKENS.fontSize.md,
  },
  textField: {
    width: "100%",
    "& .MuiInputBase-input": {
      fontSize: DESIGN_TOKENS.fontSize.md,
    },
    "& .MuiInputLabel-root": {
      fontSize: DESIGN_TOKENS.fontSize.md,
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
      maxWidth: "calc(100% - 24px)", // Account for shrink animation
    },
    "& .MuiFormHelperText-root": {
      fontSize: DESIGN_TOKENS.fontSize.xs,
    },
  },
  sideBySideContainer: {
    display: "flex",
    gap: DESIGN_TOKENS.spacing.lg,
    mb: DESIGN_TOKENS.spacing.lg,
    flexDirection: "row" as const,
    "& > *": {
      flex: 1,
      minWidth: 0, // Prevent flex items from overflowing
    },
    "@media (max-width: 480px)": {
      flexDirection: "column" as const,
      gap: DESIGN_TOKENS.spacing.md,
    },
  },
  responsiveContainer: {
    display: "flex",
    gap: DESIGN_TOKENS.spacing.lg,
    mb: DESIGN_TOKENS.spacing.lg,
    flexDirection: "row" as const,
    alignItems: "flex-start",
    "@media (max-width: 360px)": {
      flexDirection: "column" as const,
      gap: DESIGN_TOKENS.spacing.md,
    },
  },
  sideBySideFormControl: {
    fontSize: DESIGN_TOKENS.fontSize.md,
    "& .MuiInputLabel-root": {
      fontSize: DESIGN_TOKENS.fontSize.md,
      overflow: "hidden",
      textOverflow: "ellipsis",
      whiteSpace: "nowrap",
      maxWidth: "calc(100% - 32px)", // Account for shrink animation and padding
      "&.MuiInputLabel-shrink": {
        maxWidth: "calc(133% - 32px)", // Allow more space when shrunk
        transform: "translate(14px, -9px) scale(0.75)",
      },
    },
    "& .MuiSelect-select": {
      fontSize: DESIGN_TOKENS.fontSize.md,
    },
    "& .MuiInputBase-input": {
      fontSize: DESIGN_TOKENS.fontSize.md,
    },
    "& .MuiOutlinedInput-notchedOutline": {
      "& legend": {
        maxWidth: "100%",
        "& span": {
          overflow: "hidden",
          textOverflow: "ellipsis",
          whiteSpace: "nowrap",
        },
      },
    },
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const ACCORDION_STYLES = {
  summary: {
    py: 0,
    my: 0,
    maxHeight: 35,
    minHeight: 0,
  },
  details: {
    pt: DESIGN_TOKENS.spacing.sm,
    pb: DESIGN_TOKENS.spacing.lg,
  },
  marginBottom: {
    mb: DESIGN_TOKENS.spacing.lg,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const ICON_BUTTON_STYLES = {
  small: {
    p: DESIGN_TOKENS.spacing.sm,
  },
  extraSmall: {
    p: DESIGN_TOKENS.spacing.xs,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const CONTAINER_STYLES = {
  flexRow: {
    display: "flex",
    alignItems: "center",
    justifyContent: "space-between",
    width: "100%",
  },
  flexRowGap: {
    display: "flex",
    gap: DESIGN_TOKENS.spacing.lg,
  },
  centeredFlex: {
    display: "flex",
    justifyContent: "center",
    alignItems: "center",
  },
  section: {
    mb: DESIGN_TOKENS.spacing.lg,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const CHIP_SELECTOR_STYLES = {
  dense: {
    m: 0.125,
    minWidth: 28,
    height: 18,
    fontSize: DESIGN_TOKENS.fontSize.xs,
    "& .MuiChip-label": {
      px: DESIGN_TOKENS.spacing.sm,
    },
  },
  normal: {
    my: DESIGN_TOKENS.spacing.xs,
    height: 24,
    fontSize: DESIGN_TOKENS.fontSize.md,
    "& .MuiChip-label": {
      px: DESIGN_TOKENS.spacing.md,
    },
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const SELECTION_SUMMARY_STYLES = {
  container: {
    p: DESIGN_TOKENS.spacing.xs,
  },
  statsContainer: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
  },
  statItem: {
    textAlign: "center" as const,
    flex: 1,
  },
  label: {
    fontSize: DESIGN_TOKENS.fontSize.sm,
  },
  value: {
    display: "block",
    fontSize: DESIGN_TOKENS.fontSize.md,
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const OPERATION_STYLES = {
  submitButton: {
    fontSize: DESIGN_TOKENS.fontSize.xs,
    py: DESIGN_TOKENS.spacing.sm,
  },
  container: {
    mt: DESIGN_TOKENS.spacing.lg,
    display: "flex",
    justifyContent: "flex-end",
  },
} as const satisfies Record<string, SxProps<Theme>>;

export const PREVIEW_STYLES = {
  container: {
    boxShadow: `0 0 0 1px ${COMPONENT_COLORS.preview.shadow}`,
    borderColor: COMPONENT_COLORS.preview.border,
  },
} as const satisfies Record<string, SxProps<Theme>>;

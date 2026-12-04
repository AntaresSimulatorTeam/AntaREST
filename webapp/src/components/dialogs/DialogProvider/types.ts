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

import type { ValidateResult } from "react-hook-form";
import type { BasicDialogProps } from "../BasicDialog";
import type { ConfirmationDialogProps } from "../ConfirmationDialog";
import type { FormDialogProps } from "../FormDialog";

interface OpenDialogOptions extends Omit<BasicDialogProps, "open" | "children" | "content"> {
  content: BasicDialogProps["children"];
}

type OpenDialogRender = (props: { onClose: VoidFunction }) => React.ReactElement;

export interface ConfirmationOptions
  extends Omit<
    ConfirmationDialogProps,
    "open" | "onConfirm" | "onCancel" | "onClose" | "children" | "content"
  > {
  content: ConfirmationDialogProps["children"];
}

export interface PromptFieldOption {
  label?: string;
  defaultValue?: string;
  setValueAs?: (value: string) => string;
  validate?: (value: string) => ValidateResult | Promise<ValidateResult>;
  trimOnSubmit?: boolean;
}

interface PromptOptions extends Pick<FormDialogProps, "title" | "titleIcon"> {
  field?: PromptFieldOption | string;
}

export interface DialogProviderValue {
  openDialog: (options: OpenDialogOptions | OpenDialogRender) => void;
  confirm: (options: ConfirmationOptions | string) => Promise<boolean>;
  prompt: (options: PromptOptions) => Promise<string | null>;
}

type DialogPropsOmitted = "open" | "type";

export type SetDialogOptions =
  | { type: "raw"; element: React.ReactElement }
  | ({ type: "basic" } & Omit<BasicDialogProps, DialogPropsOmitted>)
  | ({ type: "confirmation" } & Omit<ConfirmationDialogProps, DialogPropsOmitted>)
  | ({ type: "prompt" } & Omit<FormDialogProps<{ field: string }>, DialogPropsOmitted>);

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

import BasicDialog from "@/components/dialogs/BasicDialog";
import ConfirmationDialog from "@/components/dialogs/ConfirmationDialog";
import StringFE from "@/components/fieldEditors/StringFE";
import useOrderedState from "@/hooks/useOrderedState";
import { useLocation } from "@tanstack/react-router";
import { Fragment, useCallback, useEffect } from "react";
import { useTranslation } from "react-i18next";
import FormDialog from "../FormDialog";
import DialogContext from "./DialogContext";
import type { DialogProviderValue, SetDialogOptions } from "./types";

export interface DialogProviderProps {
  children: React.ReactNode;
}

function getDialogProps<T extends SetDialogOptions>(options: T) {
  const { type, ...props } = options;
  return { ...props, open: true };
}

function getDialog(options: SetDialogOptions, key: string) {
  if (options.type === "raw") {
    return <Fragment key={key}>{options.element}</Fragment>;
  }

  if (options.type === "confirmation") {
    return <ConfirmationDialog key={key} {...getDialogProps(options)} />;
  }

  if (options.type === "prompt") {
    return <FormDialog key={key} {...getDialogProps(options)} />;
  }

  return <BasicDialog key={key} {...getDialogProps(options)} />;
}

function DialogProvider({ children }: DialogProviderProps) {
  const { addItem, removeItem, mapItems, clearItems } = useOrderedState<SetDialogOptions>();
  const { t } = useTranslation();
  const pathname = useLocation({ select: (location) => location.pathname });

  // Close all dialogs when the view changes
  useEffect(() => {
    clearItems();
  }, [pathname]);

  ////////////////////////////////////////////////////////////////
  // API
  ////////////////////////////////////////////////////////////////

  const openDialog = useCallback<DialogProviderValue["openDialog"]>(
    (options) => {
      if (typeof options === "function") {
        const id = addItem({
          type: "raw",
          element: options({ onClose: () => removeItem(id) }),
        });
        return;
      }

      const { content, ...rest } = options;

      const id = addItem({
        ...rest,
        type: "basic",
        children: content,
        onClose: () => removeItem(id),
      });
    },
    [addItem, removeItem],
  );

  const confirm = useCallback<DialogProviderValue["confirm"]>(
    (options) => {
      const opts = typeof options === "string" ? { content: options } : options;
      const { content, ...rest } = opts;

      return new Promise<boolean>((resolve) => {
        const id = addItem({
          ...rest,
          type: "confirmation",
          children: content,
          onConfirm: () => {
            removeItem(id);
            resolve(true);
          },
          onCancel: () => {
            removeItem(id);
            resolve(false);
          },
        });
      });
    },
    [addItem, removeItem],
  );

  const prompt = useCallback<DialogProviderValue["prompt"]>(
    (options) => {
      const { field, ...rest } = options;

      const fieldOptions = {
        trimOnSubmit: true,
        ...(typeof field === "string" ? { label: field } : field),
      };

      return new Promise<string | null>((resolve) => {
        const id = addItem({
          ...rest,
          type: "prompt",
          config: {
            defaultValues: { field: fieldOptions.defaultValue ?? "" },
          },
          onSubmit: ({ values: { field } }) => {
            removeItem(id);
            resolve(fieldOptions.trimOnSubmit ? field.trim() : field);
          },
          onCancel: () => {
            removeItem(id);
            resolve(null);
          },
          children: ({ control }) => (
            <StringFE
              label={fieldOptions.label}
              name="field"
              control={control}
              rules={{
                setValueAs: fieldOptions.setValueAs,
                validate: fieldOptions.validate,
              }}
              fullWidth
            />
          ),
          submitButtonText: t("global.validate"),
          submitButtonIcon: null,
          allowSubmitOnPristine: true,
        });
      });
    },
    [addItem, removeItem, t],
  );

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <DialogContext.Provider value={{ openDialog, confirm, prompt }}>
      {children}
      {mapItems(getDialog)}
    </DialogContext.Provider>
  );
}

export default DialogProvider;

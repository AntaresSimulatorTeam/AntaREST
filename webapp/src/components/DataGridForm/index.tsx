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

import useDialog from "@/hooks/useDialog";
import useEnqueueErrorSnackbar from "@/hooks/useEnqueueErrorSnackbar";
import useFormBlocker from "@/hooks/useFormBlocker";
import { getColumnWidth } from "@/utils/dataGridUtils";
import { toError } from "@/utils/fnUtils";
import { mergeSxProp } from "@/utils/muiUtils";
import {
  CompactSelection,
  GridCellKind,
  type DataEditorProps,
  type GridSelection,
  type Item,
} from "@glideapps/glide-data-grid";
import DeleteIcon from "@mui/icons-material/Delete";
import RedoIcon from "@mui/icons-material/Redo";
import SaveIcon from "@mui/icons-material/Save";
import UndoIcon from "@mui/icons-material/Undo";
import { Box, Button, Divider, IconButton, setRef, Stack, Tooltip } from "@mui/material";
import { produce } from "immer";
import * as R from "ramda";
import { useCallback, useEffect, useId, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useUpdateEffect } from "react-use";
import useUndo from "use-undo";
import DataGrid from "../DataGrid";
import type { RowMarkers, RowMarkersOptions, StringRowMarkerOptions } from "../DataGrid/types";
import { isStringRowMarkerOptions, toRowMarkerOptions } from "../DataGrid/utils";
import type {
  Changes,
  Data,
  DataGridFormProps,
  DataGridFormState,
  DataGridFormSubmitData,
} from "./types";
import { isValidCellValue } from "./utils";

function DataGridForm<TData extends Data>({
  defaultData,
  columns,
  allowedFillDirections = "vertical",
  rowMarkers: rowMarkersFromProps,
  getCellContent: getCellContentFromProps,
  transformCellValue,
  onSubmit,
  onSubmitSuccessful,
  onDataChange,
  onStateChange,
  onRowAppended,
  trailingRowOptions,
  sx,
  id,
  extraActions,
  apiRef,
  submitButtonText,
  submitButtonIcon = <SaveIcon />,
  hideSubmitButton = false,
  disableErrorSnackbar = false,
  isLoading = false,
  readOnly = false,
  allowRowDeletion = false,
  getRowDeletionConfirmation,
  ...dataGridProps
}: DataGridFormProps<TData>) {
  const { t } = useTranslation();
  const enqueueErrorSnackbar = useEnqueueErrorSnackbar();

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [savedData, setSavedData] = useState(defaultData);
  const [error, setError] = useState<string | null>(null);
  const [selectedRows, setSelectedRows] = useState(CompactSelection.empty());
  const { confirm } = useDialog();
  const errorId = useId();

  const [{ present: data }, { set: setData, undo, redo, canUndo: hasUndo, canRedo: hasRedo }] =
    useUndo(defaultData);
  const rowNames = useMemo(() => Object.keys(data), [data]);

  // Compare contents rather than references (`savedData !== data`) or `getChanges()`:
  // - `markAsSaved` creates a new `savedData` object for each saved row. After a partially
  //   failed submit, `savedData` is therefore never the same object as `data`, even if the user
  //   then reverts the unsaved changes, so a reference comparison would keep the form dirty.
  // - `getChanges()` doesn't report removed column keys, so it would consider the form clean.
  // `R.equals` stays cheap: it compares references first at each level, so it returns
  // immediately when `data` is `savedData` and skips unedited rows.
  const isDirty = useMemo(() => !R.equals(savedData, data), [savedData, data]);

  const isBusy = isSubmitting || isLoading;
  const canEdit = !isBusy && !readOnly;
  const canSubmit = isDirty && canEdit;
  const canUndo = hasUndo && canEdit;
  const canRedo = hasRedo && canEdit;
  const canDelete = allowRowDeletion && canEdit;
  const hasSelectedRows = selectedRows.length > 0;
  const hasError = error !== null;

  const formState = useMemo<DataGridFormState>(
    () => ({
      isDirty,
      isSubmitting,
    }),
    [isDirty, isSubmitting],
  );

  useFormBlocker({ isSubmitting, isDirty });

  useUpdateEffect(() => onDataChange?.(data), [data]);

  useUpdateEffect(() => onStateChange?.(formState), [formState]);

  useEffect(() => setRef(apiRef, { data, setData, formState }), [apiRef, data, setData, formState]);

  // TODO: measure only `defaultData`, once on mount, instead of on every `data` change.
  // Currently each edit measures every value of every column without a `width`, which is slow
  // with many rows or columns, and `Math.max(...values)` can exceed the call stack size on huge columns.
  const columnsWithAdjustedSize = useMemo(
    () =>
      columns.map((column) => ({
        ...column,
        width: getColumnWidth(column, () =>
          rowNames.map((rowName) => data[rowName][column.id]?.toString()),
        ),
      })),
    [columns, data, rowNames],
  );

  const columnIds = useMemo(() => columns.map((column) => column.id), [columns]);

  const rowMarkers = useMemo<RowMarkers>(() => {
    const options = rowMarkersFromProps && toRowMarkerOptions(rowMarkersFromProps);

    const newOptions: RowMarkersOptions = {
      ...options,
      kind: options?.kind ?? "clickable-string",
    };

    if (isStringRowMarkerOptions(newOptions)) {
      return {
        ...newOptions,
        getTitle: (index) => rowNames[index],
        width:
          options?.width ??
          getColumnWidth({ title: "", id: "" }, () => [
            ...rowNames,
            // The trailing row hint is displayed in this column too, after the add icon.
            // `###` stands in for that icon so its width is included.
            trailingRowOptions?.hint ? `### ${trailingRowOptions.hint}` : "",
          ]),
      } satisfies StringRowMarkerOptions;
    }

    return newOptions;
  }, [rowMarkersFromProps, rowNames, trailingRowOptions?.hint]);

  ////////////////////////////////////////////////////////////////
  // Utils
  ////////////////////////////////////////////////////////////////

  const getRowAndColumnNames = useCallback(
    (location: Item) => {
      const [colIndex, rowIndex] = location;
      return [rowNames[rowIndex], columnIds[colIndex]];
    },
    [rowNames, columnIds],
  );

  /**
   * Computes the modified columns of the existing rows (rows present in both
   * the saved data and the current data).
   *
   * Added and deleted rows are ignored: they are handled in `getChanges`.
   *
   * @returns An object containing, for each modified row, only its modified columns.
   */
  const getDirtyValues = () => {
    // Plain loops with a mutable accumulator: a `reduce` spreading the accumulator
    // would copy it for each row, which gets very slow with many dirty rows.
    // `Object.create(null)` for the accumulators: on a `{}`, creating a "__proto__" key
    // calls the inherited `__proto__` setter instead of adding the row.
    const dirtyValues: Changes<TData>["updated"] = Object.create(null);

    for (const rowName of rowNames) {
      const rowData = data[rowName];
      const savedRowData = savedData[rowName];

      // Same object: nothing can differ. Unedited rows keep their reference, and usually
      // only a few rows are edited, so most rows are skipped here.
      if (rowData === savedRowData) {
        continue;
      }

      // Added or deleted row: not an update, handled in `getChanges`.
      // `Object.hasOwn` rather than a truthiness check: for a row missing from the object,
      // `savedData[rowName]` can return an inherited property (e.g. "constructor").
      if (!Object.hasOwn(data, rowName) || !Object.hasOwn(savedData, rowName)) {
        continue;
      }

      // Same accumulator rule as `dirtyValues`
      const dirtyColumns: Partial<TData[string]> = Object.create(null);

      // `Object.assign` because TypeScript rejects direct writes to generic `TData` keys
      for (const columnName in rowData) {
        if (!Object.hasOwn(rowData, columnName)) {
          continue;
        }

        if (rowData[columnName] !== savedRowData[columnName]) {
          Object.assign(dirtyColumns, { [columnName]: rowData[columnName] });
        }
      }

      if (Object.keys(dirtyColumns).length > 0) {
        Object.assign(dirtyValues, { [rowName]: dirtyColumns });
      }
    }

    return dirtyValues;
  };

  /**
   * Computes the row-level changes between the saved data and the current data.
   *
   * @returns An object containing:
   * - `added`: rows that are not in the saved data, with all their values
   * - `updated`: existing rows, with only their modified columns (same as `getDirtyValues`)
   * - `deleted`: names of the rows that are no longer in the current data
   */
  const getChanges = (): Changes<TData> => {
    // No prototype: see `getDirtyValues`
    const added: Partial<TData> = Object.create(null);
    const deleted: string[] = [];

    // Row not in saved data → added
    for (const rowName in data) {
      if (!Object.hasOwn(savedData, rowName)) {
        added[rowName] = data[rowName];
      }
    }

    // Row in saved data but no longer in current data → deleted
    for (const rowName in savedData) {
      if (!Object.hasOwn(data, rowName)) {
        deleted.push(rowName);
      }
    }

    return {
      added,
      updated: getDirtyValues(),
      deleted,
    };
  };

  /**
   * Marks a row as saved by syncing it in `savedData` with its submitted value.
   *
   * Passed to `onSubmit` for submits that send several requests: if one fails,
   * the rows already saved won't be included again in the next submit's changes.
   *
   * @param rowName - Name of the row whose request succeeded (added, updated or deleted).
   */
  const markAsSaved = (rowName: string) => {
    // Functional update so successive calls don't overwrite each other.
    // Unlike an assignment, a spread creates own properties,
    // so a "__proto__" row is kept (see `getDirtyValues`)
    setSavedData((prev) => {
      // Added or updated row
      if (Object.hasOwn(data, rowName)) {
        return { ...prev, [rowName]: data[rowName] };
      }

      // Deleted row, already absent from the saved data: keep `prev` to avoid a needless update
      if (!Object.hasOwn(prev, rowName)) {
        return prev;
      }

      // Deleted row
      const next = { ...prev };
      delete next[rowName];

      return next;
    });
  };

  const appendRow = (rowName: string, rowData: TData[string]) => {
    if (Object.hasOwn(data, rowName)) {
      throw new Error(`Row "${rowName}" already exists`);
    }

    const newData = { ...data, [rowName]: rowData };

    setData(newData);

    // Integer-like keys (e.g. "123") are always listed first in an object,
    // so the new row is not necessarily the last one
    return Object.keys(newData).indexOf(rowName);
  };

  /**
   * Deletes the given rows.
   *
   * @param rowIndexes - Indexes of the rows to delete.
   */
  const deleteRows = (rowIndexes: number[]) => {
    if (rowIndexes.length === 0) {
      return;
    }

    setData(
      produce(data, (draft) => {
        for (const rowIndex of rowIndexes) {
          const rowName = rowNames[rowIndex];

          if (rowName !== undefined && Object.hasOwn(draft, rowName)) {
            delete draft[rowName];
          }
        }
      }),
    );
  };

  ////////////////////////////////////////////////////////////////
  // Content
  ////////////////////////////////////////////////////////////////

  const getCellContent = useCallback<DataEditorProps["getCellContent"]>(
    (location) => {
      const [rowName, columnName] = getRowAndColumnNames(location);
      const dataRow = data[rowName];
      const cellData = dataRow[columnName];

      // Use custom getCellContent if provided
      if (getCellContentFromProps) {
        return getCellContentFromProps(location, cellData as TData[string][keyof TData[string]]);
      }

      if (typeof cellData === "string") {
        return {
          kind: GridCellKind.Text,
          data: cellData,
          displayData: cellData,
          allowOverlay: true,
        };
      }

      if (typeof cellData === "number") {
        return {
          kind: GridCellKind.Number,
          data: cellData,
          displayData: cellData.toString(),
          allowOverlay: true,
          contentAlign: "right",
          thousandSeparator: " ",
        };
      }

      if (typeof cellData === "boolean") {
        return {
          kind: GridCellKind.Boolean,
          data: cellData,
          allowOverlay: false,
        };
      }

      return {
        kind: GridCellKind.Text,
        data: "",
        displayData: "",
        allowOverlay: true,
        readonly: true,
      };
    },
    [data, getRowAndColumnNames, getCellContentFromProps],
  );

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  const handleCellsEdited: DataEditorProps["onCellsEdited"] = (items) => {
    // Object literals so any key is kept as an own property, even "__proto__"
    // (see `getDirtyValues`). E.g. with a "__proto__" column, an Immer draft ignores
    // the new value and `R.assoc` drops the key.
    let nextData: TData | undefined;

    for (const { location, value } of items) {
      const [rowName, columnName] = getRowAndColumnNames(location);
      const newValue = value.data;

      // If transformCellValue callback is provided, it can transform the new value
      // before it's stored. Return `undefined` to use default handling, or return a custom
      // value to override the cell's new data.
      const customValue = transformCellValue?.(location, newValue, data);

      const cellValue = customValue ?? (isValidCellValue(newValue) ? newValue : undefined);

      if (cellValue !== undefined) {
        nextData ??= { ...data };
        // `Object.assign` because TypeScript rejects direct writes to generic `TData` keys.
        // Safe for a "__proto__" row: the key already exists as an own property of `nextData`.
        Object.assign(nextData, { [rowName]: { ...nextData[rowName], [columnName]: cellValue } });
      }
    }

    if (nextData) {
      setData(nextData);
    }

    return true;
  };

  const handleRowAppended = onRowAppended ? () => onRowAppended({ appendRow, data }) : undefined;

  const handleGridSelectionChange = (newSelection: GridSelection) => {
    setSelectedRows(newSelection.rows);
  };

  const handleDeleteClick = () => {
    deleteRows(selectedRows.toArray());
  };

  /**
   * Handles deletion requests from the grid (Delete key).
   *
   * @param selection - The selection to delete.
   * @returns What the grid should clear after this handler:
   * - `true`: the contents of all selected cells
   * - `false`: nothing (used here, since rows are deleted manually)
   * - a `GridSelection`: the contents of this selection only
   */
  const handleDelete = (selection: GridSelection) => {
    if (!allowRowDeletion || selection.rows.length === 0) {
      return true;
    }

    deleteRows(selection.rows.toArray());

    return false;
  };

  const handleSubmit = async (event: React.SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    // External submit buttons (`form="..."`) bypass disabled inputs
    if (!canEdit) {
      return;
    }

    const changes = getChanges();

    // Ask for confirmation before deleting rows if a confirmation function is provided
    if (getRowDeletionConfirmation && changes.deleted.length > 0) {
      const config = getRowDeletionConfirmation(changes.deleted);

      const isConfirmed = await confirm({
        alert: "warning",
        titleIcon: DeleteIcon,
        ...(typeof config === "string" ? { content: config } : config),
      });

      if (!isConfirmed) {
        return;
      }
    }

    setIsSubmitting(true);
    setError(null);

    const dataArg: DataGridFormSubmitData<TData> = {
      values: data,
      dirtyValues: changes.updated,
      changes,
      markAsSaved,
    };

    try {
      const submitRes = await onSubmit(dataArg, event);
      setSavedData(data);
      onSubmitSuccessful?.(dataArg, submitRes);
    } catch (err) {
      if (!disableErrorSnackbar) {
        enqueueErrorSnackbar(t("form.submit.error"), toError(err));
      }
      setError(toError(err).message);
    } finally {
      setIsSubmitting(false);
    }
  };

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <Box
      sx={mergeSxProp(
        {
          display: "flex",
          flexDirection: "column",
          height: 1,
          overflow: "auto",
        },
        sx,
      )}
      component="form"
      id={id}
      onSubmit={handleSubmit}
      aria-busy={isBusy}
    >
      <DataGrid
        getCellContent={getCellContent}
        columns={columnsWithAdjustedSize}
        rows={rowNames.length}
        onCellsEdited={handleCellsEdited}
        onGridSelectionChange={handleGridSelectionChange}
        onDelete={handleDelete}
        onRowAppended={handleRowAppended}
        trailingRowOptions={trailingRowOptions}
        rowMarkers={rowMarkers}
        isLoading={isLoading}
        readOnly={readOnly || isSubmitting}
        getCellsForSelection
        fillHandle
        allowedFillDirections={allowedFillDirections}
        onPaste
        {...dataGridProps}
      />
      <Stack className="DataGridForm__Footer" direction="column" gap={1.5} sx={{ mt: 1.5 }}>
        {hasError && (
          <Box id={errorId} role="alert" color="error.main" sx={{ fontSize: "0.9rem" }}>
            {error || t("form.submit.error")}
          </Box>
        )}
        <Stack gap={1.5}>
          {!hideSubmitButton && (
            <>
              <Button
                type="submit"
                disabled={!canSubmit}
                loading={isSubmitting}
                loadingPosition="start"
                variant="contained"
                startIcon={submitButtonIcon}
                aria-describedby={hasError ? errorId : undefined}
              >
                {submitButtonText || t("global.save")}
              </Button>
              <Divider orientation="vertical" flexItem />
            </>
          )}
          <Box>
            <Tooltip title={t("global.undo")}>
              <span>
                <IconButton onClick={undo} disabled={!canUndo} aria-label={t("global.undo")}>
                  <UndoIcon />
                </IconButton>
              </span>
            </Tooltip>
            <Tooltip title={t("global.redo")}>
              <span>
                <IconButton onClick={redo} disabled={!canRedo} aria-label={t("global.redo")}>
                  <RedoIcon />
                </IconButton>
              </span>
            </Tooltip>
          </Box>

          {allowRowDeletion && (
            <>
              <Divider orientation="vertical" flexItem />
              <Tooltip title={t("global.delete")}>
                <span>
                  <IconButton
                    onClick={handleDeleteClick}
                    disabled={!canDelete || !hasSelectedRows}
                    aria-label={t("global.delete")}
                    aria-keyshortcuts="Delete Backspace"
                  >
                    <DeleteIcon />
                  </IconButton>
                </span>
              </Tooltip>
            </>
          )}
          {extraActions && (
            <Box sx={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 1 }}>
              {typeof extraActions === "function" ? extraActions({ canSubmit }) : extraActions}
            </Box>
          )}
        </Stack>
      </Stack>
    </Box>
  );
}

export default DataGridForm;

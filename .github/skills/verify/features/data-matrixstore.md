# Data (Matrixstore datasets)

Users upload, search, preview, copy IDs for, download, edit metadata on, and delete shared matrix datasets in the central Matrixstore.

## Sub-features

- `data-list-search` lists and filters matrix datasets by name or contained matrix ID.
- `data-create` uploads `.csv`, `.txt`, or `.zip` matrix files into a new named dataset (with JSON format, public flag, and group permissions).
- `data-preview-download` lists matrices inside a selected dataset, previews them in `MatrixDialog`, copies matrix IDs, and downloads individual matrices.
- `data-owner-actions` (`verified-unreachable` via UI under `security.disabled: true`) edits dataset metadata, downloads the full dataset, or deletes the dataset from header icons shown only to the dataset owner.

## How to get to it (user POV)

- Sidebar `Data` → `/data`; `+` (`Add`) button to create a dataset; click a dataset row to view its matrices.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Create dataset.** `page.goto("/data")`, click `page.getByRole("button", { name: /add|create/i }).first()`. Fill dataset name in `getByRole("dialog").getByRole("textbox").first()`, attach a tab-separated CSV via `dlg.locator('input[type="file"]').setInputFiles(...)`, click `Save`. Dataset name appears in the left list.
- **Inspect files.** Click the dataset name in the left list; uploaded matrix file row appears in the right `FileTable`.
- **Side effect.** `GET /v1/matrixdataset/_search?name=<name>` returns the created dataset and its matrix IDs. Clean up with `DELETE /v1/matrixdataset/<id>`.

## Gotchas

- Under `security.disabled: true`, `state.auth.user` is `undefined`, so the owner-only header buttons (`Edit`, `Download dataset`, `Delete`) are **not rendered** in the UI (`user.id === dataset.owner.id` is false). Proving those UI buttons requires `security.disabled: false`; in the scratch stack, clean up test datasets via `DELETE /v1/matrixdataset/<id>`.

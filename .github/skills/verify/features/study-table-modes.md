# Table modes (bulk editor)

Users create, edit, and delete reusable custom table templates (entity type + chosen columns) to bulk-edit areas, links, clusters, storages, and binding constraints in a spreadsheet grid.

## Sub-features

- `table-modes-create` creates a named table template via `AddTableModeDialog` (selecting entity type and one or more columns).
- `table-modes-grid` opens a template to view and bulk-edit study entities in a spreadsheet grid.
- `table-modes-edit-delete` edits template columns/name (`UpdateTableModeDialog`) or deletes a template after confirmation.
- `table-modes-migration` automatically migrates legacy `localStorage` templates to backend API storage when present.

## How to get to it (user POV)

- `/studies/<uuid>/explore/table-modes` → `+` (`AddIcon`) to create a template; click a template in the left list → `/table-modes/<tableModeId>`; `Edit` / `Delete` actions.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; a managed study with at least one area.

- **Create template.** `page.goto("/studies/<uuid>/explore/table-modes")`, click `page.locator('[data-testid="AddIcon"]').first()`. In `getByRole("dialog")`, fill `getByRole("textbox", { name: /name/i })`. In the `Columns` `ListFE`, click `dlg.getByRole("combobox").last()`, click `page.getByRole("option").first()`, click `dlg.getByRole("button", { name: /^Add$/i })`, then click `Save` while awaiting `POST /v1/tablemode`.
- **View grid.** Template name appears in the left list and `page.locator("canvas").first()` renders the bulk-edit grid; screenshot.
- **Side effect.** `GET /v1/tablemode` returns an array of objects with snake_case keys (`table_id`, `table_name`, `table_type`, `table_columns`). Clean up with `DELETE /v1/tablemode/<table_id>`.

## Gotchas

- `Columns` uses `ListFE`: an unlabeled `Autocomplete` (`dlg.getByRole("combobox").last()`) paired with an `Add` button, not a single multi-select combobox.
- `GET /v1/tablemode` returns snake_case fields (`table_id`, `table_name`), unlike the frontend camelCase model.
- Templates are stored per user globally across studies, so delete test templates after verification to avoid residue.

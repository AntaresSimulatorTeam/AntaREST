# Study lifecycle actions

Users manage studies throughout their lifecycle from the contextual actions menu and batch selection toolbar: importing archives, editing properties/permissions/tags, copying, moving, exporting, upgrading versions, archiving/unarchiving, and deleting.

## Sub-features

- `study-import` uploads one or more study ZIP/7z archives into a chosen managed directory (`Import` button on `/studies`).
- `study-properties` edits study name, public access mode, group permissions, and tags (`UpdateStudyDialog`).
- `study-copy` duplicates a study or variant with selectable outputs and destination directory (`CopyStudyDialog`).
- `study-move` moves managed reference studies into existing or newly created managed subdirectories (`MoveStudyDialog`).
- `study-export` exports a study (with/without outputs or filtered output) as a downloadable archive (`ExportModal`).
- `study-upgrade` upgrades a reference study to a newer Antares version (`UpgradeStudyDialog`, freezes study during upgrade).
- `study-archive-unarchive` archives a managed reference study (hiding Explore/Notes/Launch) and unarchives it back to active state.
- `study-delete` deletes a managed study (and any child variants) after confirmation (`DeleteStudyDialog`).
- `study-batch-actions` multi-selects studies via card checkboxes for bulk Launch, Move, or Delete with partial-eligibility counters.

## How to get to it (user POV)

- `/studies` header `Import` button; `MoreVert` (`⋮`) actions menu on any study card or inside `/studies/<uuid>` header; card hover checkboxes → `BatchActions` toolbar.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; an unarchived managed study exists (create one first via `create-study`).

- **Properties (rename).** On `/studies/<uuid>`, click `page.locator('[data-testid="MoreVertIcon"]').first()`, click `getByRole("menuitem", { name: /properties/i })`, edit `Name` in `getByRole("dialog")`, click `Save`. Header updates to the new name.
- **Export.** Open `MoreVert` → `Export`, screenshot `ExportModal`, click `Export`. Confirm a new entry appears in `GET /v1/downloads` (and on `/tasks`).
- **Archive & Unarchive.** Open `MoreVert` → `Archive`; wait for `getByRole("button", { name: /^Unarchive$/i }).first()` (Explore/Notes disappear). Click `Unarchive` and wait for `getByRole("link", { name: /^Explore$/i })` to return.
- **Delete.** Open `MoreVert` → `Delete`, screenshot `DeleteStudyDialog`, confirm delete; URL navigates to `/studies`.
- **Side effect.** `GET /v1/studies/<uuid>` reflects renamed metadata, `archived: true/false`, and returns `404` after deletion; `GET /v1/downloads` lists the exported archive.

## Gotchas

- Menu item visibility depends on study state: `Move`, `Archive`, and `Upgrade` require a managed reference (`rawstudy`); `Upgrade` is hidden when already at the latest version (`9.3`); `Delete` requires `managed: true`.
- When deleting a study while viewing `/studies/<uuid>`, Redux removes the study immediately before the router finishes navigating to `/studies`, briefly logging `Error: No study found with ID` from `<NavHeader>` in the console (pre-existing race).
- Database storage mode (`storage_mode=database`) is currently feature-flagged off in the Create and Import dialogs.

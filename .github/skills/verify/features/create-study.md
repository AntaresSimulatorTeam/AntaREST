# Create a study

A user creates a new managed study from the Studies page; it appears in the managed list and can be opened.

## Sub-features

- `create-open-dialog` opens the `Create a new study` dialog.
- `create-submit` saves a named study (default version, filesystem storage).
- `create-listed` shows the new study in the managed list.
- `create-open` opens the study page from the list.

## How to get to it (user POV)

- Studies page (`/studies`) → `CREATE` button in the header.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open dialog.** `page.getByRole("button", { name: "Create", exact: true }).click()`. Dialog shows `Study name`, `Version`, `Permission`, `Metadata`, `Cancel`, `Save`.
- **Submit.** `dialog.getByRole("textbox", { name: "Study name" }).fill(NAME)` then `dialog.getByRole("button", { name: "Save" }).click()`. Backend log shows `POST /v1/studies?...storage_mode=filesystem ... 201`.
- **Listed.** `page.getByText(NAME)` appears in the managed list (admin badge, version).
- **Open.** Click the row; URL matches `/studies/<uuid>`.
- **Side effect.** `GET /v1/studies` contains the name with `managed: true`, `workspace: default`; a folder exists under `/tmp/antares-verify/internal/`.
- **Whole flow.** `node .github/skills/verify/scenarios/create-study.mjs` → prints `OK: ...`, screenshots in `$VERIFY_DIR/evidence/create-study/`.

## Gotchas

- No navigation after Save; waiting for a URL change times out. A success snackbar with `Open` is short-lived.
- Default version is the latest (9.3) and creation takes a few seconds.
- Re-running adds more studies; names are timestamped, so no cleanup is needed within scratch.

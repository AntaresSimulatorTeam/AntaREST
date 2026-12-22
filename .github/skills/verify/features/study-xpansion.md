# Xpansion configuration

Users initialize or delete an Antares-Xpansion configuration on a study and manage investment candidates, optimization/modeling/sensitivity settings, and uploaded resource files (constraints, weights, capacities).

## Sub-features

- `xpansion-init-delete` initializes an Xpansion configuration on an uninitialized study (`New Xpansion Config`) or deletes it.
- `xpansion-candidates` lists, searches, creates, updates, and deletes investment candidates and previews linked capacity matrices.
- `xpansion-settings` edits optimization, modeling addons (yearly weights, additional constraints), and sensitivity projection settings.
- `xpansion-resources` uploads, previews (`DataViewerDialog`), and deletes constraint, weight, and capacity files.

## How to get to it (user POV)

- `/studies/<uuid>/explore/xpansion` → `New Xpansion Config` (if uninitialized) → sub-tabs `Candidates`, `Settings`, `Constraints`, `Weights`, `Capacities`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; a fresh v9.3 managed study.

- **Initialize.** `page.goto("/studies/<uuid>/explore/xpansion")`, click `page.getByRole("button", { name: /xpansion/i }).first()`; URL redirects to `/explore/xpansion/candidates`, screenshot.
- **Settings & resources.** Visit `/explore/xpansion/settings` (wait for `getByRole("button", { name: /^Save$/i }).first()`) and `/explore/xpansion/constraints` (wait for Add/Upload control), screenshot both.
- **Side effect.** `GET /v1/studies/<uuid>/extensions/xpansion/settings` returns `200` with the initialized settings; `DELETE /v1/studies/<uuid>/extensions/xpansion` removes the configuration.

## Gotchas

- `STA-mini`'s legacy `user/expansion/settings.ini` causes `GET /v1/studies/<sta-mini-id>/extensions/xpansion/settings` to return `422 Unprocessable Entity`; test Xpansion initialization and settings on a newly created managed study instead.
- Launching an Xpansion run is performed from the Study Launch dialog (`LaunchStudiesDialog`), not inside the Xpansion tab, and requires an Antares/Xpansion solver binary.
- Pre-existing React console warnings (`handleChange`, `optional`, `<p>` containing `<div>`) appear on `/xpansion/settings`.

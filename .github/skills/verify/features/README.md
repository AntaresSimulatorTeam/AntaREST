# Antares Web verification map

Maintained source for verifying user-facing behavior of the Antares Web UI. Read this index, then use the matching feature file as the recipe.

## Baseline preconditions

- Stack started by `scripts/up.sh` (UI `http://localhost:3000`, API `http://localhost:8080`, scratch `/tmp/antares-verify`). Run `scripts/doctor.sh` and require all `OK`.
- Seed: one disk study `STA-mini` (v7, workspace `studies`, 4 areas, 3 links, 2 outputs `20201014-1427eco` & `20201014-1422eco-hello`). Auth disabled, user is `admin`.
- Never drive a stack this run did not start.

## Driving conventions

- Playwright through `scripts/pw.mjs` (`withPage(name, fn)`); scenarios live in `scenarios/`.
- Prefer ARIA roles/accessible names. `Create` needs `exact: true`.
- The studies tree opens on the **managed** root; seeded `STA-mini` is under **Disk studies → `studies`** (click the text `studies` in the left tree).
- Study creation does not navigate; the study appears in the managed list.
- For version-gated features (`>= 8.1` Renewables, `>= 8.3` Adequacy Patch, `>= 8.6` Short-Term Storages, `>= 9.2` Compatibility), create a fresh v9.3 managed study and delete it afterwards (`DELETE /v1/studies/<uuid>?children=true`).

## Proof and skip reporting

- Screenshot the action and the resulting state; add a side-effect check (API `/v1/studies`, files in scratch dirs, `backend.out`).
- Report an unreachable path with the attempted step and unmet precondition; do not substitute another path.

## Features

### Studies & navigation
- [Create a study](./create-study.md) — dialog, list appearance, open, API side effect. Scenario: `scenarios/create-study.mjs` (proven).
- [Browse and open studies](./browse-studies.md) — managed vs disk trees, list/grid views, search, filters drawer, sort, scan disk folder, open study.
- [Managed directories](./managed-directories.md) — create, nest, inline-rename, favorite, and delete managed study folders.
- [Study lifecycle actions](./study-lifecycle-actions.md) — import, properties/rename/tags, copy, move, export, upgrade, archive/unarchive, delete, batch actions.
- [Study home, notes, and variants](./study-home-and-variants.md) — overview header/stats, rich-text notes editor, variants tree, create variant, variant commands drawer.
- [Favorites, navigation shell, API docs, and 404](./favorites-and-navigation.md) — sidebar Favorites menu, collapse/expand, `/apidoc` Swagger UI, global 404 page.

### Modeling (Study Explore)
- [Modeling: map and topology](./modeling-map-and-topology.md) — D3 network map, create/delete areas & links, colors, zoom, layers & districts config.
- [Modeling: area properties, time-series, and shared matrix editor](./modeling-areas-and-series.md) — area properties form, Load/Wind/Solar/Misc-Gen matrices, shared Matrix toolbar & shortcuts.
- [Modeling: thermal, renewable, short-term storage, and reserves](./modeling-clusters-and-storages.md) — grouped cluster/storage tables, create/edit/delete, v10.0 reserves note.
- [Modeling: hydro configuration and matrices](./modeling-hydro.md) — hydro management options, inflow structure, allocation, correlation, and hydro matrices.
- [Modeling: links and binding constraints](./modeling-links-and-binding-constraints.md) — link properties & time-series, binding constraints CRUD, terms, and RHS matrices.

### Configuration, Table Modes, Xpansion, Outputs & Debug (Study Explore)
- [Study configuration](./study-configuration.md) — General (Scenario Builder/Playlist/Thematic Trimming), TS generation, Optimization, Advanced Params, Compatibility, Eco Options, Adequacy Patch, Geo Trimming.
- [Table modes (bulk editor)](./study-table-modes.md) — create, edit, delete custom table templates and bulk-edit entities in a spreadsheet grid.
- [Xpansion configuration](./study-xpansion.md) — initialize/delete Xpansion config, candidates, settings, constraints/weights/capacities.
- [Study outputs and results viewer](./study-outputs.md) — outputs list, Areas/Links/Synthesis/Digest viewer, MC modes & filters.
- [Study debug file explorer](./study-debug.md) — raw filesystem tree browser and `user/` folder/file editing.

### Tasks, Data, Settings & Infrastructure
- [Tasks](./tasks.md) — jobs/tasks/downloads table, cluster metrics, filters, refresh, unreachable simulation logs/kill.
- [Data (Matrixstore datasets)](./data-matrixstore.md) — upload, search, preview, copy ID, download, and manage shared matrix datasets.
- [General and About settings](./settings-general-and-about.md) — language/theme preferences and version/commit SHA info.
- [Users, groups, and API tokens settings](./settings-users-groups-tokens.md) — local users, groups/roles, and API bot tokens management.
- [Maintenance settings](./maintenance.md) — maintenance mode toggle and informational broadcast message.
- [Auth, launcher execution, desktop mode, and background infrastructure](./auth-and-external-integrations.md) — `verified-unreachable` capabilities requiring auth enabled, Antares binary/SLURM, PyQt6, Redis/Celery, or PostgreSQL.

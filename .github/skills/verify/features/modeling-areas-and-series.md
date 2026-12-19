# Modeling: area properties, time-series, and shared matrix editor

Users select an area to edit its general properties (with form undo/redo) and inspect or edit its Load, Wind, Solar, and Misc-Gen time-series matrices using the shared Matrix editor.

## Sub-features

- `area-properties` edits area energy costs, adequacy/dispatch flags, and output filters with undo/redo.
- `area-series-load-misc` views and edits `Load` (with stats aggregate columns) and `Misc-Gen` matrices.
- `area-series-wind-solar` views and edits `Wind` and `Solar` matrices (visible only when `enr_modelling === "aggregated"`).
- `shared-matrix-editor` provides cell/range editing, clipboard TSV paste (`Ctrl+V`), fill selection (`Ctrl+Shift+Enter`), Undo/Redo, Save `(count)`, Resize, Temporal/Column Filters, Import (file or Matrixstore), and Export/Download.

## How to get to it (user POV)

- `/studies/<uuid>/explore/modeling/areas` (auto-redirects to the first area) → sub-tabs `Properties`, `Load`, `Wind`, `Solar`, `Misc-Gen`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini` has 4 areas including `fr` with `enr_modelling: aggregated`).

- **Properties.** `page.goto("/studies/<sta-mini-id>/explore/modeling/areas/fr/properties")`, wait for `getByRole("button", { name: /^Save$/i })`, screenshot.
- **Series matrices.** Visit `/load`, `/wind`, `/solar`, and `/misc-gen` under `/studies/<sta-mini-id>/explore/modeling/areas/fr/`; wait for `page.locator("canvas").first()` (Glide Data Grid canvas) on each and screenshot.
- **Side effect.** `GET /v1/studies/<uuid>/areas/<area-id>/properties/form` and `GET /v1/studies/<uuid>/raw?path=input/load/series/load_<area-id>` reflect persisted edits.

## Gotchas

- The `Wind` and `Solar` tabs are only shown when `enr_modelling === "aggregated"` (configured under Configuration → Advanced Parameters); when set to `"clusters"`, the `Renewables` tab replaces them.
- The Matrix grid renders on an HTML `<canvas>` (Glide Data Grid), so individual cell values are not DOM text nodes; verify matrix mutations via the toolbar Save counter and the backend `/raw` API.

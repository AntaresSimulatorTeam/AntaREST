# Modeling: hydro configuration and matrices

Users configure per-area hydraulic modeling—management options, inflow structure, spatial allocation, spatial correlation, and hydraulic time-series/capacity matrices.

## Sub-features

- `hydro-forms` edits `Management Options`, `Inflow Structure`, `Allocation`, and `Correlation` forms (with undo/redo).
- `hydro-matrices` views and edits `Daily Power and Energy Credits`, `Reservoir Levels`, `Water Values`, `Hydro Storage`, `Run of River`, `Min Gen` (v8.6+), and hourly/daily power/energy limits (v9.2+ with `hydroPmax === "hourly"`).

## How to get to it (user POV)

- `/studies/<uuid>/explore/modeling/areas/<area-id>/hydro/{management-options,inflow-structure,allocation,correlation,daily-power-and-energy-credits,reservoir-levels,water-values,hydro-storage,run-of-river,min-gen,max-hourly-gen-power,max-hourly-pump-power,max-daily-gen-energy,max-daily-pump-energy}`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini` has hydro data for `fr`, `de`, `es`, `it`).

- **Forms.** Visit `/management-options`, `/inflow-structure`, `/allocation`, and `/correlation` under `/studies/<sta-mini-id>/explore/modeling/areas/fr/hydro/`; wait for `page.getByRole("button", { name: /^Save$/i }).first()`, screenshot.
- **Matrices.** Visit `/reservoir-levels` (or `/water-values`, `/hydro-storage`, `/run-of-river`); wait for `page.locator("canvas").first()`, screenshot.
- **Side effect.** `GET /v1/studies/<uuid>/areas/<area-id>/hydro/{form,inflow-structure,allocation/form,correlation/form}` returns saved values.

## Gotchas

- `/hydro/inflow-structure` renders **two** `Save` buttons (one for the inflow-structure form and one for its matrix), so `getByRole("button", { name: /^Save$/i })` fails strict mode unless `.first()` is used.
- `min-gen` requires study version `>= 8.6.0`; the four hourly/daily max power/energy limit tabs require study version `>= 9.2.0` AND `hydroPmax === "hourly"` in Configuration → Compatibility.

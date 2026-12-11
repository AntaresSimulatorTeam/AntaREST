# Modeling: thermal clusters, renewable clusters, short-term storages, and reserves

Users manage per-area generation and storage assets in grouped tables—creating, duplicating, deleting, and editing parameters and time-series for thermal clusters, renewable clusters, short-term storages (plus additional constraints), and reserves.

## Sub-features

- `clusters-thermal` manages thermal clusters (`/thermals`, `/thermals/$thermalId/{parameters, time-series/*}`).
- `clusters-renewable` manages renewable clusters (`/renewables`, requires study `>= 8.1` and `enr_modelling === "clusters"`).
- `clusters-st-storage` manages short-term storages (`/storages`, requires study `>= 8.6`; costs & additional constraints require `>= 9.2`).
- `clusters-reserves` (`verified-unreachable` via UI creation today) manages area reserves, needs matrices, and thermal certifications (`/reserves/{general,needs,certifications}`, requires study `>= 10.0`).

## How to get to it (user POV)

- `/studies/<uuid>/explore/modeling/areas/<area-id>/{thermals,renewables,storages,reserves}` → `Add` button (`CreateDialog`), row click for detail view, multi-select checkboxes for delete/duplicate.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; a v9.3 managed study with at least one area (e.g. `Area A` → ID `area a`).

- **Thermal cluster.** `page.goto("/studies/<uuid>/explore/modeling/areas/area a/thermals")`, click `getByRole("button", { name: /^Add$/i })`. In `getByRole("dialog")`, fill `getByRole("textbox", { name: /^Name$/i })`, fill `getByLabel(/^Group$/i)` with `"Nuclear"`, press `Escape` to close the Autocomplete popper, then click `Save`. Cluster appears in the grouped table; verify in `GET /v1/studies/<uuid>/areas/area a/clusters/thermal`.
- **Short-term storage.** Same flow on `/storages` (group `"Battery"`); verify in `GET /v1/studies/<uuid>/areas/area a/storages`.
- **Renewable cluster.** Set `renewableGenerationModelling: "clusters"` via Configuration → Advanced Parameters (or `PUT /v1/studies/<uuid>/config/advancedparameters/form`), then open `/renewables` and repeat the `Add` flow (group `"Solar PV"`).
- **Side effect.** `GET /v1/studies/<uuid>/areas/<area-id>/{clusters/thermal,clusters/renewable,storages}` lists each created asset.

## Gotchas

- In `CreateDialog` on v9.3 studies, `Group` is a required MUI `Autocomplete` (`freeSolo`, ARIA role `combobox`, not `textbox`): locate it with `getByLabel(/^Group$/i)` and press `Escape` after filling so the dropdown popper does not intercept clicks on `Save`.
- `STA-mini` is v7, so `Renewables` (`>= 8.1`) and `Short-Term Storages` (`>= 8.6`) are not available on `STA-mini`; create a v9.3 study to test them.
- `clusters-reserves` is **unreachable** via newly created UI studies because `/v1/studies/_versions` currently tops out at `9.3` while the Reserves tab is gated on study version `>= 10.0.0` (and editing further requires `includeReserves` in Optimization config).

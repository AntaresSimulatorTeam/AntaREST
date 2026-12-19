# Modeling: map and topology

Users view and edit the study's geographical network on an interactive D3 map, creating and deleting areas and links, customizing area colors, zooming, and configuring map layers and districts.

## Sub-features

- `map-areas-crud` searches, creates (`CreateAreaDialog`), selects, recolors, and deletes areas.
- `map-links` views and deletes links connected to a selected area.
- `map-zoom-and-layers` switches layer chips and zooms in/out on the D3 network graph.
- `map-config-layers-districts` opens Map Settings (`SettingsIcon`) to manage custom Layers and Districts and assign areas via boolean grids.

## How to get to it (user POV)

- `/studies/<uuid>` → `Explore` → `Modeling` → `Map` (`/studies/<uuid>/explore/modeling/map`).
- Left `Areas` panel (`+` to add area), map layer chips, zoom buttons, and top-right gear (`SettingsIcon`) for Layers & Districts.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; an unarchived managed study exists (to avoid mutating `STA-mini`).

- **Create areas.** `page.goto("/studies/<uuid>/explore/modeling/map")`, click `page.locator('[data-testid="AddIcon"]').first()`, fill area name in `getByRole("dialog").getByRole("textbox").first()`, click `Create`/`Save`. Area appears in the left list and on the map.
- **Map config.** Click `page.locator('[data-testid="SettingsIcon"]').first()`, verify `getByRole("tab", { name: /layers/i })` renders, switch to `getByRole("tab", { name: /districts/i })`, screenshot both.
- **Side effect.** `GET /v1/studies/<uuid>/areas` returns the created areas (with normalized lowercase IDs); `GET /v1/studies/<uuid>/layers` and `/districts` reflect layer/district edits.

## Gotchas

- Area IDs in URLs and API calls are normalized lowercase (e.g. `"Area A"` → `"area a"`).
- Default layer `"0"` (`All`) is excluded from layer-assignment editing.
- Archived studies redirect `/explore/*` back to `/studies/<uuid>`.

# Study configuration

Users configure simulation-wide settings for a study: general parameters (with Scenario Builder, Scenario Playlist, and Thematic Trimming dialogs), thermal time-series generation, optimization preferences, advanced parameters, compatibility, economic options, adequacy patch, and geographic trimming.

## Sub-features

- `config-general` edits mode, calendar/horizon, MC years, and output profiles; opens `ScenarioBuilderDialog`, `ScenarioPlaylistDialog`, and `ThematicTrimmingDialog`.
- `config-ts-generation` configures thermal time-series count/outage details and triggers async generation (tracked by `FreezeStudy`).
- `config-optimization` edits simplex range, infeasible behavior, export MPS, hurdle costs, transmission capacities, thermal constraints, and reserves toggle (`>= 10.0`).
- `config-advanced-params` edits RNG seeds, spatial correlations, UC mode, hydro/shedding, and `renewableGenerationModelling` (`>= 8.1`).
- `config-compatibility` edits compatibility options such as `hydroPmax` (`>= 9.2`).
- `config-eco-options` bulk-edits area economic/dispatch options in table mode.
- `config-adequacy-patch` edits adequacy patch general settings and area perimeter (`>= 8.3`).
- `config-geo-trimming` bulk-edits synthesis and year-by-year output filtering for areas, links, and binding constraints.

## How to get to it (user POV)

- `/studies/<uuid>/explore/configuration/{general,ts-generation,optimization,advanced-params,compatibility,eco-options,adequacy-patch/general,adequacy-patch/perimeter,geo-trimming/areas}`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; use a v9.3 managed study (so version-gated tabs like Compatibility and Adequacy Patch are available).

- **Form tabs.** Navigate to `/general`, `/optimization`, `/advanced-params`, `/compatibility`, and `/adequacy-patch/general` under `/studies/<uuid>/explore/configuration/`; wait for `getByRole("button", { name: /^Save$/i }).first()` on each and screenshot.
- **TS Generation.** Navigate to `/ts-generation`; wait for `getByRole("button", { name: /generate/i }).first()`, screenshot.
- **Table tabs.** Navigate to `/eco-options` and `/geo-trimming/areas`; wait for `page.locator("canvas").first()`, screenshot.
- **Side effect.** `GET /v1/studies/<uuid>/config/{general,optimization,advancedparameters,compatibility,adequacypatch}/form` returns persisted settings.

## Gotchas

- `Adequacy Patch` requires study version `>= 8.3.0`; `Compatibility` requires `>= 9.2.0`; `STA-mini` (v7) hides both tabs.
- Opening Scenario Builder, Scenario Playlist, or Thematic Trimming while General form fields (`nbYears`, `buildingMode`, `selectionMode`, `thematicTrimming`) are dirty displays a warning `OkDialog` requiring save first.
- Forms include an unsaved-changes navigation blocker (`useFormBlocker`) that prompts before leaving when dirty.

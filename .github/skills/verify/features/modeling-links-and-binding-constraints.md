# Modeling: links and binding constraints

Users inspect and edit transmission links (properties and time-series) and create, duplicate, configure, and delete binding constraints along with their RHS time-series matrices.

## Sub-features

- `modeling-links` browses study links and edits link properties (asset type, hurdles, transmission capacity, style, filters) and time-series matrices (single matrix `< 8.2`, split `Parameters`/`Capacities` tabs `>= 8.2`).
- `modeling-binding-constraints-crud` creates, duplicates, and deletes binding constraints (`AddConstraintDialog`, `DuplicateConstraintDialog`).
- `modeling-binding-constraints-edit` configures constraint parameters (enabled, group `>= 8.7`, time step, operator, link/thermal terms) and edits RHS time-series matrices.

## How to get to it (user POV)

- `/studies/<uuid>/explore/modeling/links` (auto-redirects to first link) → `Properties` / `Time Series` tabs.
- `/studies/<uuid>/explore/modeling/binding-constraints` → `+` (`AddIcon`), `Duplicate`, `Delete`, `Parameters` / `Time Series` tabs.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini` has 3 links; use a fresh managed study for creating binding constraints).

- **Links.** `page.goto("/studies/<sta-mini-id>/explore/modeling/links")`, wait for URL `/modeling/links/.+/properties`, wait for `getByRole("button", { name: /^Save$/i }).first()`, screenshot. Click `getByRole("tab", { name: /time.?series/i }).first()`, wait for `page.locator("canvas").first()`, screenshot.
- **Binding constraints.** On a managed study, `page.goto("/studies/<uuid>/explore/modeling/binding-constraints")`, click `page.locator('[data-testid="AddIcon"]').first()`, fill `Name` in `getByRole("dialog")`, click `Save` while awaiting `POST /bindingconstraints` (`page.waitForResponse(...)`). Constraint appears in the left list.
- **Side effect.** `GET /v1/studies/<uuid>/links` and `GET /v1/studies/<uuid>/bindingconstraints` list the persisted links and binding constraints.

## Gotchas

- The link tab label is `"Time Series"` (space, not hyphen); match with `/time.?series/i`.
- Binding constraint creation uses an **optimistic UI update**: the new name appears in the left list immediately before `POST /v1/studies/<uuid>/bindingconstraints` finishes. Always await the `POST` response (or poll the API) before asserting persistence.
- `group` and scenarized RHS matrices (`_lt`/`_eq`/`_gt`) require study version `>= 8.7.0`; output filters require `>= 8.3.0`.

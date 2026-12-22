# Favorites, navigation shell, API docs, and 404

Users navigate the app via a collapsible permanent sidebar with a Favorites menu, Recent Study shortcut, unread Tasks badge, WebSocket status indicator, embedded Swagger API documentation, and a global 404 page.

## Sub-features

- `nav-favorites` stars/unstars studies, managed directories, and external directories and jumps to them from the sidebar `Favorites` section.
- `nav-sidebar` collapses/expands the sidebar drawer, shows version tooltip on the logo, and displays a `Recent Study` shortcut after opening a study.
- `nav-apidoc` loads interactive Swagger UI at `/apidoc` backed by `/openapi.json`.
- `nav-404` renders the global `PageNotFound` view on unmatched URLs.

## How to get to it (user POV)

- Left sidebar on all authenticated routes; star icon (`Add to favorites` / `Remove from favorites`) on study cards, study header, and directory tree items; sidebar `API` → `/apidoc`; any invalid URL → 404 page.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini`).

- **Favorite study.** Open `/studies/<sta-mini-id>`, wait for `getByRole("link", { name: /^Explore$/i })`, click `getByRole("button", { name: /add to favorites/i }).first()`. Button switches to `Remove from favorites` and `STA-mini` appears in the sidebar Favorites list; verify `GET /v1/favorites/studies` includes the ID, then click `Remove from favorites` to restore.
- **API docs.** `page.goto("/apidoc")`, wait for `page.locator(".swagger-ui")` to be visible, screenshot.
- **404 page.** `page.goto("/does-not-exist-404")`, wait for `page.getByText(/404|not found/i).first()`, screenshot.
- **Side effect.** `GET /v1/favorites` and `GET /v1/favorites/studies` reflect starred items; `GET /openapi.json` returns `200`.

## Gotchas

- The sidebar `Favorites` section is hidden when the user has zero favorites.
- On `/studies`, hidden star icons may exist inside collapsed sidebar/tree DOM nodes; prefer starring from the study header (`getByRole("button", { name: /add to favorites/i }).first()`) or scoping to a visible card.
- `GET /v1/favorites/studies` returns an array of study IDs (or objects depending on endpoint); use `DELETE /v1/favorites/studies/<uuid>` for cleanup.

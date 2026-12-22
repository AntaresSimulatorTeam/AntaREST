# General and About settings

Users configure their UI language and color theme under General settings, and inspect the application version, Git commit SHA, and repository link under About.

## Sub-features

- `settings-general-prefs` switches UI language (`en` / `fr`) and theme mode (`system` / `light` / `dark`).
- `settings-about-info` displays Antares Web version, copyable Git commit SHA, and GitHub link.

## How to get to it (user POV)

- Sidebar `Settings` → `/settings` (redirects to `/settings/general`) and `About` tab → `/settings/about`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **General.** `page.goto("/settings/general")`, verify `Language` and theme controls render, screenshot. (If changing language/theme during a test, restore to `en` / default afterwards so subsequent tests see English labels.)
- **About.** `page.goto("/settings/about")`, verify version string matches `GET /version` (e.g. `2.34.0`) and commit SHA + copy button render, screenshot.
- **Side effect.** `curl localhost:8080/version` returns matching `version` and `gitcommit`.

## Gotchas

- Language and theme preferences persist in browser `localStorage`; changing language to French will break English ARIA selectors in the same browser context unless reset.

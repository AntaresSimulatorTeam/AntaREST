# Browse and open studies

Users browse managed studies and disk (workspace) studies in list or grid view, search/filter/sort them, scan external disk folders, and open a study to see its summary, notes and actions.

## Sub-features

- `browse-managed` lists managed studies (tree `Managed Studies`).
- `browse-disk` lists studies of a disk workspace (tree `Disk Studies` → `studies`).
- `browse-view-modes` switches between List and Grid views (persisted in `localStorage`).
- `browse-search-filter-sort` searches by text, opens the `Filters` drawer (type, management, archive, versions, users, groups, tags), toggles references/descendants, and sorts by name or date.
- `browse-scan-disk` triggers an on-demand workspace folder scan via `ScanDirectoryDialog`.
- `browse-open` opens a study page (`Jobs`, `Notes`, `Explore`, `Copy to database`, `Launch`).

## How to get to it (user POV)

- Sidebar `Studies` → `/studies`; left tree → `Managed Studies` or `Disk Studies` → `studies`; header search bar, `Filters` button, view-mode/sort/scan controls; click a study title to open `/studies/<uuid>`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini`).

- **Disk list.** `page.goto("/studies")`, `page.getByText("studies", { exact: true }).first().click()`. Header reads `(1 studies)` and a row shows `STA-mini`, `v7`, path `/studies`.
- **View mode & sort.** Toggle Grid/List via `getByRole("button", { name: /grid/i })` / `getByRole("button", { name: /list/i })`; open sort menu via `getByRole("combobox").first()`.
- **Search & filters.** Fill `page.getByPlaceholder("Search")` with `"STA-mini"` and press `Enter` (row remains visible); clear to reset. Click `getByRole("button", { name: /^Filters$/i })` to open the drawer (`Filter` / `Reset` buttons); click `Reset` to restore defaults and close.
- **Scan external folder.** While inside `Disk Studies` → `studies`, click `getByRole("button", { name: /scan/i }).first()` to open `ScanDirectoryDialog` (shows recursive scan checkbox in web mode).
- **Open.** `page.getByText("STA-mini").first().click()`; URL `/studies/<uuid>`; page shows the notes text (`Création du modèle TYNDP 2018…`), `Areas` (`4`) and `Links` (`3`), link `Explore` (`getByRole("link", { name: /^Explore$/i })`), and buttons `Copy to database` and `Launch` (`getByRole("button", { name: ... })`).
- **Side effect.** `curl localhost:8080/v1/studies` lists `STA-mini` with `workspace: studies`; scanning calls `POST /v1/watcher/_scan`.

## Gotchas

- Initial view is the managed root and shows `(0 studies)` until a study is created; that is not a failure.
- Tree headings are `Managed Studies` / `Disk Studies` in the DOM (styled uppercase via CSS), and button labels are `"Explore"`, `"Copy to database"`, `"Launch"` (also styled uppercase).
- `onClick` to open a study is attached to the study title text, not the outer card/row.
- `SearchStudies` is an always-visible `type="search"` input (`getByPlaceholder("Search")`), not an expandable button; clearing it immediately resets the search filter.
- In `FiltersDrawer`, the apply button is `"Filter"` (not `"Apply"`), and clicking `"Reset"` automatically closes the drawer.
- `4` / `Areas` and `3` / `Links` are rendered as separate sibling nodes (`ListItemText` primary/secondary), so `getByText("4 Areas")` will not match.
- `Explore` is a `RouterButton` (`role="link"`), whereas `Copy to database` and `Launch` are `role="button"`.
- Notes are rendered in French from the seed study.

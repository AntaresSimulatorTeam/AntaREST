# Browse and open studies

Users browse managed studies and disk (workspace) studies, and open one to see its summary, notes and actions.

## Sub-features

- `browse-managed` lists managed studies (tree `Managed Studies`).
- `browse-disk` lists studies of a disk workspace (tree `Disk Studies` → `studies`).
- `browse-open` opens a study page (`Jobs`, `Notes`, `Explore`, `Copy to database`, `Launch`).

## How to get to it (user POV)

- Sidebar `Studies` → `/studies`; left tree → `studies` under `Disk Studies`; click a study title.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini`).

- **Disk list.** `page.goto("/studies")`, `page.getByText("studies", { exact: true }).first().click()`. Header reads `(1 studies)` and a row shows `STA-mini`, `v7`, path `/studies`.
- **Open.** `page.getByText("STA-mini").first().click()`; URL `/studies/<uuid>`; page shows the notes text (`Création du modèle TYNDP 2018…`), `Areas` (`4`) and `Links` (`3`), link `Explore` (`getByRole("link", { name: /^Explore$/i })`), and buttons `Copy to database` and `Launch` (`getByRole("button", { name: ... })`).
- **Side effect.** `curl localhost:8080/v1/studies` lists `STA-mini` with `workspace: studies`.

## Gotchas

- Initial view is the managed root and shows `(0 studies)` until a study is created; that is not a failure.
- Tree headings are `Managed Studies` / `Disk Studies` in the DOM (styled uppercase via CSS), and button labels are `"Explore"`, `"Copy to database"`, `"Launch"` (also styled uppercase).
- `onClick` to open a study is attached to the study title text, not the outer card/row.
- `4` / `Areas` and `3` / `Links` are rendered as separate sibling nodes (`ListItemText` primary/secondary), so `getByText("4 Areas")` will not match.
- `Explore` is a `RouterButton` (`role="link"`), whereas `Copy to database` and `Launch` are `role="button"`.
- Notes are rendered in French from the seed study.

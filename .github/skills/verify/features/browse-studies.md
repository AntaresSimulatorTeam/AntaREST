# Browse and open studies

Users browse managed studies and disk (workspace) studies, and open one to see its summary, notes and actions.

## Sub-features

- `browse-managed` lists managed studies (tree "Managed studies").
- `browse-disk` lists studies of a disk workspace (tree "Disk studies" → `studies`).
- `browse-open` opens a study page (`Jobs`, `Notes`, `Explore`, `Copy to database`, `Launch`).

## How to get to it (user POV)

- Sidebar `Studies` → `/studies`; left tree → `studies` under Disk studies; click a study row.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini`).

- **Disk list.** `page.goto("/studies")`, `page.getByText("studies", { exact: true }).first().click()`. Header reads `(1 studies)` and a row `STA-mini`, v7, path `/studies`.
- **Open.** `page.getByText("STA-mini").first().click()`; URL `/studies/<uuid>`; page shows the notes text (`Création du modèle TYNDP 2018…`), `4 Areas`, `3 Links`, buttons `EXPLORE`, `COPY TO DATABASE`, `LAUNCH`.
- **Side effect.** `curl localhost:8080/v1/studies` lists `STA-mini` with `workspace: studies`.

## Gotchas

- Initial view is the managed root and shows `(0 studies)` until a study is created; that is not a failure.
- Notes are rendered in French from the seed study.

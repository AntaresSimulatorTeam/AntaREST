# Tasks

The Tasks page lists background jobs and tasks launched from the app.

## Sub-features

- `tasks-open` opens the page.
- `tasks-list` shows launched jobs/tasks after an action that spawns one.

## How to get to it (user POV)

- Sidebar `Tasks` → `/tasks`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open.** `page.goto("/tasks")`, screenshot; the sidebar `Tasks` item is highlighted and the page renders without console errors.
- **List.** After triggering a task (e.g. a study copy via the study page menu), the entry appears here; cross-check with `curl localhost:8080/v1/tasks`.

## Gotchas

- Not yet driven end to end beyond opening the page; the local launcher has no Antares binary (`path/to/700`), so `Launch` jobs will fail. Use copy/export tasks instead for non-empty lists.

# Tasks

The Tasks page lists background jobs and tasks launched from the app.

## Sub-features

- `tasks-open` opens the page.
- `tasks-list` shows launched jobs/tasks after an action that spawns one.

## How to get to it (user POV)

- Sidebar `Tasks` → `/tasks`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open.** `page.goto("/tasks")`, screenshot; the sidebar `Tasks` item is highlighted and the table renders with headers `Jobs`, `Type`, `Cluster`, `Date`, `User`, `Action`.
- **List.** Trigger a copy task (e.g. open `STA-mini` and click `Copy to database`, which starts a `COPY` task immediately with no dialog), then navigate to `/tasks` right away (within 60 s). A `Copy` row (`Study STA-mini (<id>) copy`) appears; cross-check with `curl localhost:8080/v1/tasks` (`type: "COPY"`).

## Gotchas

- Completed tasks older than **1 minute** are filtered out client-side on `/tasks` even though `GET /v1/tasks` still returns them; navigate to `/tasks` immediately after triggering a fast copy.
- Study/output **Export** tasks are excluded from the `/v1/tasks` view on `/tasks` and appear instead as `Download` rows from `GET /v1/downloads` (which persist until expiration, without the 1-minute cutoff).
- The local launcher has no Antares binary (`path/to/700`), so `Launch` jobs will fail. Use copy or export instead for non-empty lists.

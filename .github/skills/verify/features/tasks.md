# Tasks

The Tasks page lists simulation jobs, background tasks, and prepared file downloads, alongside launcher cluster metrics and filtering/sorting controls.

## Sub-features

- `tasks-open` opens `/tasks` and renders the jobs table (`Jobs`, `Type`, `Cluster`, `Date`, `User`, `Action`) and cluster metrics block.
- `tasks-list` shows launched background tasks (e.g. `COPY`) after triggering one.
- `tasks-downloads` shows export downloads (`DOWNLOAD` rows) with ready download link or failure log.
- `tasks-filter-sort` filters by running-only checkbox, user search, and task type dropdown, plus Refresh and Date/User sorting.
- `tasks-launch-logs-kill` (`verified-unreachable` locally) streams live simulation STDOUT/STDERR logs, shows progress bars, and kills running jobs.

## How to get to it (user POV)

- Sidebar `Tasks` → `/tasks` (clears the sidebar unread task badge).

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open.** `page.goto("/tasks")`, wait for `getByRole("columnheader", { name: /Jobs/i })`, screenshot; sidebar `Tasks` is highlighted and headers `Jobs`, `Type`, `Cluster`, `Date`, `User`, `Action` render.
- **Filter & refresh.** Toggle the running-only checkbox (`page.getByRole("checkbox").first()`), open the type filter (`page.getByRole("combobox").first()`), and click `getByRole("button", { name: /refresh/i }).first()`.
- **Task list.** Trigger a copy task (e.g. open `STA-mini` and click `Copy to database`, which starts a `COPY` task immediately with no dialog), then navigate to `/tasks` right away (within 60 s). A `Copy` row (`Study STA-mini (<id>) copy`) appears; cross-check with `curl localhost:8080/v1/tasks` (`type: "COPY"`).
- **Downloads.** Export any study via `MoreVert` → `Export`, then open `/tasks`: a `Download` row appears with a ready download link; cross-check with `curl localhost:8080/v1/downloads`.

## Gotchas

- Completed tasks older than **1 minute** are filtered out client-side on `/tasks` even though `GET /v1/tasks` still returns them; navigate to `/tasks` immediately after triggering a fast copy.
- Study/output **Export** tasks are excluded from the `/v1/tasks` view on `/tasks` and appear instead as `Download` rows from `GET /v1/downloads` (which persist until expiration, without the 1-minute cutoff).
- `tasks-launch-logs-kill` is **unreachable** in the default scratch stack because `launcher.launchers[0].binaries.700` is a placeholder (`path/to/700`) with no installed Antares Simulator binary; use copy or export instead for non-empty lists.

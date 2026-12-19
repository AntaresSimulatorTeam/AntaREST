# Auth, launcher execution, desktop mode, and background infrastructure (unreachable in default stack)

Capabilities confirmed in source that require authentication enabled, external binaries/clusters, GUI dependencies, or Redis/Celery infrastructure not provisioned by `scripts/up.sh`.

## Sub-features

- `auth-jwt-login-logout` (`verified-unreachable`) — `/login` form, `?redirect=` preservation, JWT access/refresh tokens (`POST /v1/login`, `POST /v1/refresh`), Axios 401 auto-logout, and sidebar `Sign Out`.
- `auth-external-ldap` (`verified-unreachable`) — external HTTP LDAP login fallback (`POST <url>/auth`) with `UserLdap` auto-provisioning and group mapping.
- `launcher-simulation-execution` (`verified-unreachable`) — running Antares Simulator / Xpansion jobs via Local or SLURM launchers (`POST /v1/launcher/run/{study_id}`), live progress/logs (`LogModal`), kill job, scheduled `run_at` runs, and solver presets.
- `desktop-systray-mode` (`verified-unreachable`) — PyQt6 system tray app (`antarest/gui.py`), OS system workspaces, and desktop Vite build (`MODE=desktop`).
- `distributed-workers-and-celery` (`verified-unreachable`) — Redis EventBus fan-out, remote `ArchiveWorker` (`antarest/worker/archive_worker_main.py`), and Celery Beat/Worker periodic maintenance (matrix/blob/task/variable-view GC, auto-archiver, disk analyzer, SLURM load cache).
- `cli-admin-tools` (`verified-unreachable`) — `antarest/tools/admin.py` (`fix-tasks-status`, `reindex-tables` requiring PostgreSQL + `db.db_admin_url`).

## How to get to it (user POV)

- `/login` (redirects to `/studies` immediately when `security.disabled: true`), `Launch` button → `LaunchStudiesDialog`, CLI entry points `python antarest/gui.py`, `python antarest/tools/admin.py`, `python antarest/worker/archive_worker_main.py`, and Celery app `antarest/maintenance/app.py`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: **none of these can be proven end-to-end against the default `scripts/up.sh` stack**; each requires its specific prerequisite below.

- **Auth & LDAP.** Start backend with `security.disabled: false`, `security.jwt_key`, and (for LDAP) a reachable `security.external_auth.url` gateway, then navigate to `/login`.
- **Simulation execution.** Configure a real Antares Simulator binary in `launcher.launchers[].binaries` (local) or SSH access to a SLURM cluster (`type: slurm`), then submit `LaunchStudiesDialog`.
- **Desktop / Workers / CLI.** Install optional `desktop` group (`PyQt6`) + GUI session for `gui.py`; run Redis + Celery worker/beat + `archive_worker_main.py` for distributed tasks; configure PostgreSQL `db.db_admin_url` for `admin.py reindex-tables`.

## Gotchas

- `scripts/up.sh` intentionally generates `security.disabled: true`, SQLite DB, no Redis/Celery, and a placeholder binary `700: path/to/700`.
- Visiting `/login` on the default stack immediately authenticates via `GET /v1/auth` (`false`) and redirects away from the login form.
- Submitting `LaunchStudiesDialog` on the default stack starts a job that immediately fails because `path/to/700` does not exist.

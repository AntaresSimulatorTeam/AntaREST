# Production Deployment Guide

This guide describes how to deploy Antares Web in a multi-worker production environment. For running Antares Web locally
from source, see [Build from source](./installation.md).

## Architecture Overview

A production deployment separates web serving, stateful services, scheduled maintenance, and simulation execution into
distinct components:

![Production deployment architecture](./assets/media/img/production_deployment.svg)

All backend components (API server, pre-start job, Celery Beat, Celery Worker) are built from the same container image
(`Dockerfile`) and share the same YAML configuration file, pointed to by the
[`ANTAREST_CONF`](./configuration.md#antarest_conf) environment variable.

---

## Core Components

### 1. Reverse Proxy and Web Frontend

**Role:** Terminates TLS, serves the static React frontend (`webapp/dist`), and forwards API HTTP and WebSocket
requests to the Web API server.

**Operational requirements:**

- Serve the built frontend files from `webapp/dist` with SPA fallback to `/index.html`.
- Serve a `/config.json` file telling the browser where to reach the API and WebSocket endpoints (see
  `resources/deploy/web.config.json`):
  ```json
  {
    "restEndpoint": "/api",
    "wsEndpoint": "/api/ws"
  }
  ```
- Proxy `/api/` to the API server with:
  - WebSocket upgrade headers (`Upgrade` and `Connection`) for `/api/ws`.
  - A large body size limit (for example `1G` in Nginx) to allow uploading study archives.
  - An extended read timeout (for example `1200s`) for long-running imports, exports, and operations.
- See `resources/deploy/nginx.conf` for a reference Nginx configuration.

**Relevant configuration:**

- [`root_path`](./configuration.md#root_path): set to `"/api"` when the reverse proxy exposes the API under `/api/` and
  strips the prefix before forwarding.
- [`api_prefix`](./configuration.md#api_prefix): leave empty (`""`) when the reverse proxy handles the `/api/` prefix.

---

### 2. Web API Server

**Role:** Serves the REST API and WebSockets, handles user authentication and permissions, manages studies and
variants, and submits simulation jobs to launchers.

**How to run:**

Using the container entrypoint (`scripts/start.sh`):

- **Default mode** (`./scripts/start.sh`): starts Gunicorn with Uvicorn workers bound to `0.0.0.0:5000`. Configure the
  worker count with `GUNICORN_WORKERS` (defaults to `2 * CPU + 1`).
- **Multi-port mode** (`./scripts/start.sh --no-gunicorn`): starts `ANTARES_NB_WORKERS` independent single-worker
  processes listening on consecutive ports (`5000`, `5001`, ..., capped at `30`) for environments with an upstream load
  balancer.
- **Writable `/logs` directory:** Both default Gunicorn configurations (`conf/gunicorn.py` and `conf/gunicorn-single.py`)
  write access and error logs to `/logs/gunicorn.*.log`, and the container image does not create `/logs`. Mount a
  writable `/logs` volume into the API container (or override the Gunicorn config to log to stdout/stderr).

**Important:**

- Leave [`server.services`](./configuration.md#services) **empty** in production. Do not run embedded background
  services inside HTTP workers—use the dedicated Celery maintenance components instead.
- `scripts/start.sh` and `conf/gunicorn.py` assign [`ANTAREST_WORKER_ID`](./configuration.md#antarest_worker_id) values
  `1..N` **per container**, not globally across multiple API containers. When using a SLURM launcher, each worker stores
  its job-tracking state in `<local_workspace>/workspace-<ANTAREST_WORKER_ID>`. Run a single multi-worker API container
  per shared SLURM `local_workspace`—or, if running multiple API containers against the same `local_workspace`, use a
  custom startup command that assigns stable, globally unique `ANTAREST_WORKER_ID` values across all containers.

**Relevant configuration:**

- [`ANTAREST_CONF`](./configuration.md#antarest_conf) *(env)*: path to the YAML configuration file (required).
- [`ANTAREST_WORKER_ID`](./configuration.md#antarest_worker_id) *(env)*: unique worker integer ID (assigned
  automatically within a single container by `scripts/start.sh` and `conf/gunicorn.py`).
- [`security`](./configuration.md#security): set `disabled: false`, a strong `jwt.key`, `login.admin.pwd`, and
  optionally [`external_auth`](./configuration.md#external_auth).
- [`server`](./configuration.md#server): `worker_threadpool_size` and empty `services: []`.
- [`tasks`](./configuration.md#tasks): `max_workers` for in-process asynchronous API tasks (imports, exports, etc.).
- [`debug`](./configuration.md#debug): **must be set to `false`** in production (defaults to `true`, which logs every
  SQL query).
- [`desktop_mode`](./configuration.md#desktop_mode): keep `false` in production.
- [`logging`](./configuration.md#logging): set `level`, `logfile`, and optionally `json: true` for log aggregation.
- [`cache`](./configuration.md#cache): local cache eviction check interval (`checker_delay`).

---

### 3. PostgreSQL Database and Pre-start Initialization

**Role:** Stores all application state—users, groups, permissions, study and variant metadata, job history, task
tracking, and (when enabled) database-mode studies. PostgreSQL is required for multi-worker production deployments
(SQLite is only intended for local/desktop installations).

**Pre-start initialization (`scripts/pre-start.sh`):**

Stop all existing API server instances before running `scripts/pre-start.sh`, then run it **once** prior to starting
the new instances:

```shell
export ANTAREST_CONF=/path/to/application.yaml
./scripts/pre-start.sh
```

This script performs two steps:

1. Applies pending database schema migrations (`alembic upgrade head`). See [Database Management](./database.md) for
   details on migrations and rollbacks.
2. Marks **all** `RUNNING` and `PENDING` background tasks in the database as `FAILED`
   (`python antarest/tools/admin.py fix-tasks-status -c "$ANTAREST_CONF"`). Because this updates every active task
   unconditionally, running `scripts/pre-start.sh` during a rolling upgrade while older API instances are still serving
   traffic would mark their in-progress tasks as failed. For zero-downtime / rolling upgrades, run only
   `alembic upgrade head` instead of the full pre-start script.

**Relevant configuration:**

- [`db`](./configuration.md#db):
  - `url`: PostgreSQL connection URL used by the application at runtime.
  - `admin_url`: PostgreSQL URL used for schema migrations and **required** by `scripts/pre-start.sh` (`admin.py` fails
    if `admin_url` is unset). May be set to the same value as `url` if that database user already has sufficient
    privileges.
  - Connection pooling: tune `pool_size`, `pool_max_overflow`, `pool_recycle`, `pool_pre_ping`, `pool_use_lifo`, and
    `db_connect_timeout` to fit your worker count and PostgreSQL connection limits. Keep `pool_use_null: false`.

---

### 4. Redis

**Role:** Coordinates state across all API workers and powers scheduled maintenance:

- **Event bus:** propagates real-time WebSocket notifications and remote worker task messages across all API workers.
- **Shared cache:** keeps cached study metadata synchronized across workers.
- **Celery broker and result backend:** queues periodic maintenance tasks and stores their results (uses Redis database
  `1` by default when the `celery` section is omitted).

Redis is **required** whenever running more than one API worker or using Celery maintenance tasks.

**Relevant configuration:**

- [`redis`](./configuration.md#redis): `host`, `port`, and `password`. Note that the automatically derived Celery Redis
  URL does not percent-encode `redis.password`; if your password contains URL-reserved characters (such as `#`, `@`,
  `:`, or `/`), configure `celery.broker_url` and `celery.result_backend` explicitly with a percent-encoded password.
- [`celery`](./configuration.md#celery): optional section to customize `broker_url`, `result_backend`, and
  `result_expires`. Whenever a `celery` section is present in YAML (even if only to change `result_expires`), you
  **must** explicitly set both `broker_url` and `result_backend` as well—otherwise they remain empty instead of being
  derived from `redis`.

---

### 5. Scheduled Maintenance (Celery Beat & Celery Worker)

**Role:** Runs all recurring background maintenance tasks independently of the web API server:

- **Workspace scanning:** discovers studies on disk in external workspaces and synchronizes them with the database.
- **Garbage collection:** cleans up unused matrices, unused variant blobs, expired cached output variable views, and
  old background task records.
- **Auto-archiving:** archives inactive studies and old file outputs, and purges stale variant snapshots.
- **Disk monitoring:** logs workspace disk usage (and updates Prometheus gauges) and computes per-study disk space
  usage for managed studies.
- **Launcher load caching:** periodically refreshes HPC/launcher load metrics so the UI does not query SLURM on every
  request.

Maintenance is split into two processes started via `scripts/start.sh`:

| Component | Command | Scaling | Role & Notes |
| --- | --- | --- | --- |
| **Celery Beat** | `./scripts/start.sh celery-beat` | **Exactly 1 instance** | Schedules periodic tasks onto the `maintenance` queue. Running more than one Beat instance causes duplicate task scheduling. Set `CELERYBEAT_SCHEDULE` to a writable file path if the working directory is read-only. |
| **Celery Worker** | `./scripts/start.sh celery-worker` | 1 or more instances | Executes tasks from the `maintenance` queue. Configure with `CELERY_CONCURRENCY` (default `1`) and `CELERY_POOL` (default `solo`). Must have access to PostgreSQL, Redis, shared file storage, and SLURM SSH credentials (for launcher load caching). |

**Relevant configuration:**

- [`ANTAREST_CONF`](./configuration.md#antarest_conf) *(env)*: required by both Celery Beat and Celery Worker.
- [`celery`](./configuration.md#celery) and [`redis`](./configuration.md#redis): broker, result backend, and result
  expiration.
- Maintenance schedules, retention periods, and dry-run flags under [`storage`](./configuration.md#storage):
  - **Workspace scan:** [`watcher_scan_sleeping_time`](./configuration.md#watcher_scan_sleeping_time),
    [`watcher_scan_dry_run`](./configuration.md#watcher_scan_dry_run)
  - **Matrix GC:** [`matrix_gc_sleeping_time`](./configuration.md#matrix_gc_sleeping_time),
    [`matrix_gc_dry_run`](./configuration.md#matrix_gc_dry_run),
    [`matrix_gc_retention_time`](./configuration.md#matrix_gc_retention_time)
  - **Blob GC:** [`blob_gc_sleeping_time`](./configuration.md#blob_gc_sleeping_time),
    [`blob_gc_dry_run`](./configuration.md#blob_gc_dry_run)
  - **Variable view GC:** [`variable_view_gc_sleeping_time`](./configuration.md#variable_view_gc_sleeping_time),
    [`variable_view_gc_dry_run`](./configuration.md#variable_view_gc_dry_run),
    [`variable_view_gc_retention_days`](./configuration.md#variable_view_gc_retention_days)
  - **Task history GC:** [`tasks_gc_sleeping_time`](./configuration.md#tasks_gc_sleeping_time),
    [`tasks_gc_dry_run`](./configuration.md#tasks_gc_dry_run),
    [`tasks_gc_retention_days`](./configuration.md#tasks_gc_retention_days)
  - **Auto-archiving:** [`auto_archive_cron`](./configuration.md#auto_archive_cron),
    [`auto_archive_sleeping_time`](./configuration.md#auto_archive_sleeping_time),
    [`auto_archive_threshold_days`](./configuration.md#auto_archive_threshold_days),
    [`auto_archive_dry_run`](./configuration.md#auto_archive_dry_run),
    [`snapshot_retention_days`](./configuration.md#snapshot_retention_days)
  - **Disk monitoring:** [`disk_usage_log_cron`](./configuration.md#disk_usage_log_cron),
    [`disk_usage_log_sleeping_time`](./configuration.md#disk_usage_log_sleeping_time),
    [`disk_space_analyzer_cron`](./configuration.md#disk_space_analyzer_cron),
    [`disk_space_analyzer_sleeping_time`](./configuration.md#disk_space_analyzer_sleeping_time)
- Launcher load caching under [`launcher`](./configuration.md#launcher):
  [`launcher_cache_sleeping_time`](./configuration.md#launcher_cache_sleeping_time),
  [`launcher_cache_validity_time`](./configuration.md#launcher_cache_validity_time).

---

### 6. Shared File Storage

**Role:** Persists study directories, deduplicated matrices, variant user resources (blobs), archived studies,
simulation outputs, and temporary files (imports, exports, downloads).

All API server instances and Celery workers must mount these directories at the **same paths** with consistent read/write
permissions.

**Relevant configuration** (all under [`storage`](./configuration.md#storage)):

- [`workspaces`](./configuration.md#workspaces): defines the `default` workspace (managed studies) and any additional
  external workspaces (with optional group access and regex scan filters).
- [`matrixstore`](./configuration.md#matrixstore) & [`matrixstore_format`](./configuration.md#matrixstore_format):
  location and internal format (`tsv`, `parquet`, or `feather`) for shared matrices.
- [`blobstore`](./configuration.md#blobstore): storage for variant user resources.
- [`archive_dir`](./configuration.md#archive_dir) & [`archive_format`](./configuration.md#archive_format): location and
  compression format (`.zip` or `.7z`; `.7z` requires `p7zip-full` / `7z`, which is included in the default
  `Dockerfile`).
- [`output`](./configuration.md#output): chooses whether imported simulation outputs are stored inside each study
  directory (`IN_STUDY_FILE_TREE`) or in a shared output directory (`OUT_OF_STUDY_FILE_TREE` at
  `out_of_study.storage_dir`).
- [`tmp_dir`](./configuration.md#tmp_dir) &
  [`download_default_expiration_timeout_minutes`](./configuration.md#download_default_expiration_timeout_minutes):
  temporary staging and export download directory.
- [`allow_deletion`](./configuration.md#allow_deletion): controls whether studies in non-default workspaces can be
  deleted from the application.
- [`study.storage.database_mode_enabled`](./configuration.md#study): enables storing studies in PostgreSQL alongside
  file-based studies.

---

### 7. Simulation Launchers

**Role:** Executes Antares Simulator studies. Multi-worker production deployments must use one or more remote **SLURM**
HPC launchers over SSH.

> **Note:** The `local` launcher tracks running solver subprocesses in-memory per worker and is only supported in
> single-worker deployments. In a multi-worker setup, cancelling a local job routed to a different worker marks the job
> as failed without stopping the solver process.

**Operational notes for SLURM:**

- Mount the SSH private key (if using key authentication) and a persistent `local_workspace` directory on the API server
  for job staging and logs.
- Ensure every API worker sharing a SLURM `local_workspace` has a unique
  [`ANTAREST_WORKER_ID`](./configuration.md#antarest_worker_id) (see [Web API Server](#2-web-api-server)).
- Ensure the Celery Worker can also reach the SLURM login node over SSH if you use periodic launcher load caching.

**Relevant configuration:**

- [`launcher`](./configuration.md#launcher): `default`, `launchers` list ([`slurm`](./configuration.md#slurm-type-slurm)
  for multi-worker production; [`local`](./configuration.md#local-type-local) for single-worker deployments only), and
  cache refresh intervals.

---

## Optional Components

### Remote Archive Workers

**Role:** Dedicated worker processes deployed close to remote or slow network filesystems (such as Windows/SMB shares)
so that unarchiving simulation outputs happens locally on the storage host rather than transferring large archives over
the network.

**How to run:**

```shell
python -m antarest.worker.archive_worker_main \
  -c /path/to/application.yaml \
  -w <workspace_name> \
  -l <local_root_path>
```

**Relevant configuration:**

- [`tasks.remote_workers`](./configuration.md#remote_workers): registers each remote worker and its queues (e.g.
  `unarchive_<workspace_name>`).
- [`redis`](./configuration.md#redis): used by the API server and remote workers to exchange task messages.

### External Authentication

**Role:** Delegates user authentication and group membership lookup to an external LDAP/directory web service instead
of local accounts.

**Relevant configuration:**

- [`security.external_auth`](./configuration.md#external_auth): `url`, `default_group_role`, `add_ext_groups`, and
  `group_mapping`.

### Monitoring & Structured Logging

**Role:** Exposes Prometheus metrics (HTTP requests, database pools/sessions, background tasks, workspace disk usage)
at `/metrics/` and outputs ECS-formatted JSON logs for centralized log aggregation.

**Relevant configuration:**

- [`metrics`](./configuration.md#metrics): enable `prometheus` and set `multiprocess: true` when running multiple
  Gunicorn workers.
- [`PROMETHEUS_MULTIPROC_DIR`](./configuration.md#prometheus_multiproc_dir) *(env)*: required writable directory when
  `metrics.prometheus.multiprocess` is `true` (cleared automatically at startup by `scripts/start.sh`).
- [`logging`](./configuration.md#logging): set `json: true` for structured JSON logs.

---

## Deployment Checklist

1. **Provision infrastructure:** PostgreSQL database, Redis instance, and shared persistent storage volumes.
2. **Build or pull images:** build the backend image from `Dockerfile` and the frontend static assets (`webapp/dist`,
   see [Build from source](./installation.md)).
3. **Create the production configuration:** write your YAML configuration file (see [Configuration](./configuration.md)
   and `resources/deploy/config.prod.yaml` for a starting point) and verify:
   - `debug: false` and `desktop_mode: false`
   - `security.disabled: false` with a strong `jwt.key` and `login.admin.pwd`
   - `db.url` and `db.admin_url` configured (required by `scripts/pre-start.sh`)
   - `server.services: []` (empty)
   - `redis` configured (and explicit `celery.broker_url` / `celery.result_backend` if `redis.password` has
     URL-reserved characters or if you define a `celery` section)
   - `root_path: "/api"` if served behind a reverse proxy under `/api/`
4. **Initialize / migrate the database:** stop existing API server instances, then run `./scripts/pre-start.sh` once
   with `ANTAREST_CONF` set (or run only `alembic upgrade head` during a rolling upgrade).
5. **Start the backend services:**
   - Web API server (`./scripts/start.sh` or `./scripts/start.sh --no-gunicorn`) with a writable `/logs` mount
   - **One** Celery Beat scheduler (`./scripts/start.sh celery-beat`)
   - One or more Celery Workers (`./scripts/start.sh celery-worker`)
   - Any optional Remote Archive Workers (`python -m antarest.worker.archive_worker_main ...`)
6. **Start the reverse proxy:** configure Nginx (or equivalent) to serve `webapp/dist` + `/config.json` and proxy
   `/api/` (HTTP + WebSockets) to the Web API server.
7. **Verify the deployment:** confirm login works in the browser, WebSocket notifications connect, `/metrics/` responds
   (if enabled), and Celery Beat/Worker logs show periodic maintenance tasks running cleanly.

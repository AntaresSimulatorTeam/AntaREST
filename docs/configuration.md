# Application Configuration Documentation

In the following, we will be exploring how to edit your application configuration file. <br>
As explained in the main documentation readme file, you can use the following command line 
to start the API:

```shell
python3 antarest/main.py -c resources/application.yaml --auto-upgrade-db --no-front
```

The `-c` option here describes the path towards the configuration `.yaml` file. If this option is
not fed to the program, it defaults to `./config.yaml`.

<br>
In this documentation, you will have a global overview of the configuration 
file structure and details for each of the `.yaml` fields with specifications regarding
type of data and the default values, and descriptions of those fields.


# File Structure

- [Security](#security)
- [Database](#db)
- [Storage](#storage)
- [Launcher](#launcher)
- [Logging](#logging)
- [Root Path](#root_path)
- [API Prefix](#api_prefix)
- [Desktop Mode](#desktop_mode)
- [Debug](#debug)
- [Cache](#cache)
- [Tasks](#tasks)
- [Server](#server)
- [Redis](#redis)
- [Celery](#celery)
- [Metrics](#metrics)
- [Environment Variables](#environment-variables)

# security

This section defines the settings for application security, authentication, and groups.

## **disabled**

- **Type:** Boolean
- **Default value:** false
- **Description:** If set to `false`, user identification will be required when launching the app.

## **jwt**

### **key**

- **Type:** String (usually a Base64-encoded one)
- **Default value:** ""
- **Description:** JWT (Json Web Token) secret key for authentication.

## **login**

### **admin**

#### **pwd**

- **Type:** String
- **Default value:** ""
- **Description:** Admin user's password.

## **external_auth**

This subsection is about setting up an external authentication service that lets you connect to an LDAP using a web
service. The group names and their IDs are obtained from the LDAP directory.

### **url**

- **Type:** String
- **Default value:** None
- **Description:** External authentication URL. Leave unset or empty to use local authentication.

### **default_group_role**

- **Type:** Integer
- **Default value:** 10
- **Description:** Default user role for external authentication
    - `ADMIN = 40`
    - `WRITER = 30`
    - `RUNNER = 20`
    - `READER = 10`

### **add_ext_groups**

- **Type:** Boolean
- **Default value:** false
- **Description:** Whether to add external groups to user roles.

### **group_mapping**

- **Type:** Dictionary
- **Default value:** {}
- **Description:** Groups of the application: Keys = Ids, Values = Names. Example:
    - 00000001: espace_commun
    - 00001188: drd
    - 00001574: cnes

```yaml
# example for security settings
security:
  disabled: false
  jwt:
    key: best-key
  login:
    admin:
      pwd: root
  external_auth:
    url: ""
    default_group_role: 10
    group_mapping:
      id_ext: id_int
    add_ext_groups: false
```

# db

This section presents the configuration of application's database connection.

## **url**

- **Type:** String
- **Default value:** ""
- **Description:** The Database URL. For example, `sqlite:///database.db` for a local SQLite DB
  or `postgresql://postgres_user:postgres_password@postgres_host:postgres_port/postgres_db` for a PostgreSQL DB.

## **admin_url**

- **Type:** String
- **Default value:** None
- **Description:** The URL you can use to directly access your database.

## **pool_use_null**

- **Type:** Boolean
- **Default value:** false
- **Description:** If set to `true`, connections are not pooled. This parameter should be kept at `false` to avoid
  issues.

## **db_connect_timeout**

- **Type:** Integer
- **Default value:** 10
- **Description:** The timeout (in seconds) for database connection creation. *Not used for SQLite DB.*

## **pool_recycle**

- **Type:** Integer
- **Default value:** None
- **Description:** Prevents the pool from using a particular connection that has passed a certain time in seconds. An
  often-used value is 3600, which corresponds to an hour. *Not used for SQLite DB.*

## **pool_size**

- **Type:** Integer
- **Default value:** 5
- **Description:** The maximum number of permanent connections to keep. *Not used for SQLite DB.*

## **pool_use_lifo**

- **Type:** Boolean
- **Default value:** false
- **Description:** Specifies whether the Database should use the Last-in-First-out method. It is commonly used in cases
  where the most recent data entry is the most important and applies to the application context. Therefore, it's better
  to set this parameter to `true`. *Not used for SQLite DB.*

## **pool_pre_ping**

- **Type:** Boolean
- **Default value:** false
- **Description:** Connections that are closed from the server side are gracefully handled by the connection pool and
  replaced with a new connection. *Not used for SQLite DB.*

## **pool_max_overflow**

- **Type:** Integer
- **Default value:** 10
- **Description:** Temporarily exceeds the set pool_size if no connections are available. *Not used for SQLite DB.*

```yaml
# example for db settings
db:
  url: "postgresql://postgres:My:s3Cr3t/@127.0.0.1:30432/antares"
  admin_url: "postgresql://{{postgres_owner}}:{{postgres_owner_password}}@{{postgres_host}}:{{postgres_port}}/{{postgres_db}}"
  pool_recycle: 3600
  pool_max_overflow: 10
  pool_size: 5
  pool_use_lifo: true
  pool_use_null: false
```

# storage

The following section configuration parameters define the application paths and services options.

## **tmp_dir**

- **Type:** Path
- **Default value:** `tempfile.gettempdir()` (
  documentation [here](https://docs.python.org/3/library/tempfile.html#tempfile.gettempdir))
- **Description:** The temporary directory for storing temporary files. An often-used value is `./tmp`.

## **matrixstore**

- **Type:** Path
- **Default value:** `./matrixstore`
- **Description:** Antares Web extracts matrices data and shares them between managed studies to save space. These
  matrices are stored here.

## **archive_dir**

- **Type:** Path
- **Default value:** `./archives`
- **Description:** The directory for archived (zipped) studies.

## **archive_format**

- **Type:** String, possible values: `.zip` or `.7z`
- **Default value:** `.zip`
- **Description:** Compression format used when archiving studies. Using `.7z` requires the `7z` command-line tool to be
  installed on the server.

## **workspaces**

- **Type:** Dictionary
- **Default value:** {}
- **Description:** Different workspaces where the application expects to find studies. Keys = Folder names, Values =
  workspace settings with 4 fields:
    - `groups`: List of groups corresponding to the workspace (default [])
    - `path`: Path of the workspace (default `Path()`)
    - `filter_in`: List of regex. If a folder does not contain a file whose name matches one of the regex, it's not
      scanned (default [".*"])
    - `filter_out`: List of regex. If a folder contains any file whose name matches one of the regex, it's not scanned (
      default [])

> NOTE: If a directory is to be ignored by the watcher, place a file named `AW_NO_SCAN` inside.
> Workspace paths must not overlap (one workspace cannot be located inside another). When `desktop_mode` is enabled,
> only the `default` workspace may be configured.

Examples:

```yaml
default:
  path: /home/john/Projects/antarest_data/internal_studies/
studies:
  path: /home/john/Projects/antarest_data/studies/
staging_studies:
  path: /home/john/Projects/antarest_data/staging_studies/
```

```yaml
default:
  path: /studies/internal
"public":
  path: /mounts/public
  filter_in:
    - .*
  filter_out:
    - ^R$
    - System Volume Information
    - .*RECYCLE.BIN
    - .Rproj.*
    - ^.git$
    - ^areas$
"aws_share_2":
  path: /mounts/aws_share_2
  groups:
    - test
"sedre_archive":
  path: /mounts/sedre_archive
  groups:
    - sedre
```

## **allow_deletion**

- **Type:** Boolean
- **Default value:** false
- **Description:** Indicates if studies found in non-default workspace can be deleted by the application.

## **matrix_gc_sleeping_time**

- **Type:** Integer
- **Default value:** 3600 (corresponds to 1 hour)
- **Description:** Time in seconds to sleep between two garbage collections (which means matrix suppression).

## **matrix_gc_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, matrices will never be removed. Else, the ones that are unused will.

## **matrix_gc_retention_time**

- **Type:** Integer
- **Default value:** 3600
- **Description:** Only unused matrices that have been created for longer than this time (in seconds) will be deleted.

## **auto_archive_sleeping_time**

- **Type:** Integer
- **Default value:** 3600 (corresponds to 1 hour)
- **Description:** Time in seconds between maintenance passes archiving inactive studies and old file outputs.
  Cannot be set at the same time as a non-empty `auto_archive_cron`. In Celery mode, `auto_archive_cron` has a
  non-empty default and remains active unless explicitly cleared with `auto_archive_cron: ""`.

## **auto_archive_cron**

- **Type:** String (5-field cron expression)
- **Default value:** `"0 20-23,0-7 * * *"`
- **Description:** Cron schedule for automatic archiving in Celery mode (by default, every hour between 20:00 and
  07:00 UTC). Cannot be set to a non-empty value at the same time as `auto_archive_sleeping_time`. Set to `""` to
  disable cron scheduling and use `auto_archive_sleeping_time` instead.

## **auto_archive_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, report eligible studies and file outputs without archiving them.

## **auto_archive_threshold_days**

- **Type:** Integer
- **Default value:** 60
- **Description:** Number of days after the last study access date before it should be archived.

File outputs of managed studies are archived after this threshold (60 days by default),
measured from their last successful unarchiving date when present, or otherwise from the date in their output ID.
The unarchiving date is recorded only after successful unarchiving; reading or discovering an output does not change it.
Old outputs without an unarchiving date are eligible from the first maintenance pass, with no deployment grace period.
Outputs with neither an unarchiving date nor a valid ID date, and Parquet outputs, are excluded from this independent archival.
Inactive raw studies are archived as a whole, together with their variants. A raw study is kept as long as
one of its variants is in use, which means that, within the same period, the variant was accessed or updated,
or one of its outputs was created or unarchived.
Outputs of variants follow the same date rule, regardless of study activity.
Unarchiving a whole study renews its last access date and the grace period of its restored,
uncompressed in-study outputs. Outputs that remain zipped or are stored outside the study are unaffected.

## **snapshot_retention_days**

- **Type:** Integer
- **Default value:** 7
- **Description:** Snapshots of variant not updated or accessed for **snapshot_retention_days** days will be cleared.

## **watcher_lock**

- **Type:** Boolean
- **Default value:** true
- **Description:** Prevents multiple watcher instances from starting within `watcher_lock_delay` seconds of each other.
  Set to `false` to disable this safeguard.

## **watcher_lock_delay**

- **Type:** Integer
- **Default value:** 10
- **Description:** Cooldown period (in seconds) before another watcher instance is allowed to start when
  `watcher_lock` is `true`.

## **watcher_scan_sleeping_time**

- **Type:** Integer
- **Default value:** 900 (corresponds to 15 minutes)
- **Description:** Time in seconds between workspace scans that discover studies on disk and synchronize them with the
  database.

## **watcher_scan_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, scans workspaces and logs discovered studies without updating the database (Celery mode).

## **download_default_expiration_timeout_minutes**

- **Type:** Integer
- **Default value:** 1440 (corresponds to 1 day)
- **Description:** Minutes before your study download will be cleared. The value could be less than the default one as a
  user should download his study pretty soon after the download becomes available.

## **matrixstore_format**

- **Type:** String, possible values: `tsv`, `parquet` or `feather`
- **Default value:** `tsv`
- **Description:** Matrixstore internal storage format. `tsv` is the Antares studies format but to improve performance
and to reduce the disk space allocated to these matrices, you can choose other formats supported by the app. 
It doesn't impact users as it's for internal usage only, matrices will be displayed the same way no matter the format.


## **blobstore**

- **Type:** Path
- **Default value:** `./blobstore`
- **Description:** Antares Web uses this folder to store user resource of variants instead of storing them in DB.

## **blob_gc_sleeping_time**

- **Type:** Integer
- **Default value:** 86400 (corresponds to 1 day)
- **Description:** Time in seconds to sleep between two garbage collections (which means blob suppression).

## **blob_gc_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, blobs will never be removed. Else, the ones that are unused will.

## **variable_view_gc_sleeping_time**

- **Type:** Integer
- **Default value:** 3600 (corresponds to 1 hour)
- **Description:** Time in seconds between cleanup passes removing expired cached output variable views.

## **variable_view_gc_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, reports expired output variable views without deleting them.

## **variable_view_gc_retention_days**

- **Type:** Integer
- **Default value:** 30
- **Description:** Number of days since last access before cached output variable views become eligible for deletion.

## **tasks_gc_sleeping_time**

- **Type:** Integer
- **Default value:** 86400 (corresponds to 1 day)
- **Description:** Time in seconds between cleanup passes purging old background task records (Celery mode).

## **tasks_gc_dry_run**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, reports old background tasks eligible for cleanup without deleting them (Celery mode).

## **tasks_gc_retention_days**

- **Type:** Integer
- **Default value:** 30
- **Description:** Number of days after creation before background task records are deleted (Celery mode).

## **disk_usage_log_cron**

- **Type:** String (5-field cron expression)
- **Default value:** `"0 * * * *"`
- **Description:** Cron schedule for logging workspace disk usage and updating disk usage metrics (by default, every
  hour; Celery mode).

## **disk_usage_log_sleeping_time**

- **Type:** Integer
- **Default value:** 300 (corresponds to 5 minutes)
- **Description:** Fallback interval in seconds for workspace disk usage logging when `disk_usage_log_cron` is set to
  `""` or invalid (Celery mode).

## **disk_space_analyzer_cron**

- **Type:** String (5-field cron expression)
- **Default value:** `"0 1 * * *"`
- **Description:** Cron schedule for computing per-study disk space usage for managed studies (by default, daily at
  01:00 UTC; Celery mode).

## **disk_space_analyzer_sleeping_time**

- **Type:** Integer
- **Default value:** 300 (corresponds to 5 minutes)
- **Description:** Fallback interval in seconds for per-study disk space analysis when `disk_space_analyzer_cron` is set
  to `""` or invalid (Celery mode).

## **study**

### **storage**

#### **database_mode_enabled**

- **Type:** Boolean
- **Default value:** false
- **Description:** Enables storing studies in the database in addition to file-based study storage.

## **output**

### **default_storage_type**

- **Type:** String, possible values: `IN_STUDY_FILE_TREE` or `OUT_OF_STUDY_FILE_TREE`
- **Default value:** `IN_STUDY_FILE_TREE`
- **Description:** Storage type to use by default when importing simulation results from the HPC.

### **out_of_study**

#### **storage_dir**

- **Type:** Path
- **Default value:** `./outputs`
- **Description:** Path containing all outputs using `OUT_OF_STUDY_FILE_TREE`.

```yaml
# example for storage settings
storage:
  tmp_dir: /home/jon/Projects/antarest_data/tmp
  matrixstore: /home/jon/Projects/antarest_data/matrices
  archive_dir: /home/jon/Projects/antarest_data/archives
  allow_deletion: false
  matrix_gc_sleeping_time: 3600
  matrix_gc_dry_run: False
  workspaces:
    default:
      path: /home/jon/Projects/antarest_data/internal_studies/
    studies:
      path: /home/jon/Projects/antarest_data/studies/
    staging_studies:
      path: /home/jon/Projects/antarest_data/staging_studies/
```

# launcher

This section provides the launcher with specified options and defines the settings for solver binaries.

## **default**

- **Type:** String
- **Default value:** `local`
- **Description:** `id` of the default launcher configuration. Must match the `id` of one of the entries defined in
  `launchers` (when `launchers` is provided).

## **launcher_cache_sleeping_time**

- **Type:** Integer
- **Default value:** 30
- **Description:** Interval in seconds at which the Celery maintenance worker refreshes cached launcher load information.

## **launcher_cache_validity_time**

- **Type:** Duration (seconds, or ISO 8601 duration such as `PT10M`)
- **Default value:** 600 (10 minutes)
- **Description:** Maximum age of cached launcher load information before the application falls back to querying the
  launcher directly.

## **launchers**

- **Type:** List of launcher configurations (`type: local` or `type: slurm`)
- **Default value:** None
- **Description:** List of configured launchers. Every entry requires the following common fields, followed by the
  fields specific to its `type` (`local` or `slurm`):
    - `id` (String, required): Unique identifier for this launcher (referenced by `launcher.default` and API calls).
    - `name` (String, required): Display name shown to users in the UI.
    - `type` (String, required): Launcher backend type (`local` or `slurm`).

### **local** (`type: local`)

#### **enable_nb_cores_detection**

- **Type:** Boolean
- **Default value:** true
- **Description:** Automatically detects the available CPUs on the host (defaulting to the host CPU count minus 2,
  minimum 1). If `false`, `nb_cores` is used instead (defaulting to 22). Keeping this option enabled is recommended.

#### **nb_cores**

Used only when `enable_nb_cores_detection` is `false`. Values must satisfy `1 <= min <= default <= max`.
These bounds configure the CPU selector in the UI launch dialog; they are not enforced server-side for direct API
requests to the local launcher.

##### **min**

- **Type:** Integer
- **Default value:** 1
- **Description:** Minimum number of CPUs selectable in the launch dialog.

##### **default**

- **Type:** Integer
- **Default value:** 22
- **Description:** Default number of CPUs pre-selected in the launch dialog.

##### **max**

- **Type:** Integer
- **Default value:** 24
- **Description:** Maximum number of CPUs selectable in the launch dialog.

#### **time_limit**

Time limit bounds (in hours) displayed in the UI launch dialog. Values must satisfy `1 <= min <= default <= max`.
The local launcher does **not** enforce a runtime time limit: local simulations run until completion or manual
cancellation.

##### **min**

- **Type:** Integer
- **Default value:** 1
- **Description:** Minimum job time limit selectable in the launch dialog (in hours).

##### **default**

- **Type:** Integer
- **Default value:** 48
- **Description:** Default job time limit pre-selected in the launch dialog (in hours).

##### **max**

- **Type:** Integer
- **Default value:** 48
- **Description:** Maximum job time limit selectable in the launch dialog (in hours).

#### **binaries**

- **Type:** Dictionary
- **Default value:** {}
- **Description:** Binary paths for various Antares solver versions (supports both legacy format like `880` and dotted
  format like `9.2`). Example:

```yaml
700: /home/john/Antares/antares_web_data/antares-solver/antares-8.0-solver
800: /home/john/Antares/antares_web_data/antares-solver/antares-8.0-solver
810: /home/john/Antares/antares_web_data/antares-solver/antares-8.3-solver
820: /home/john/Antares/antares_web_data/antares-solver/antares-8.3-solver
830: /home/john/Antares/antares_web_data/antares-solver/antares-8.3-solver
840: /home/john/Antares/antares_web_data/antares-solver/antares-8.4-solver
850: /home/john/Antares/antares_web_data/antares-solver/antares-8.5-solver
860: /home/john/Antares/antares_web_data/antares-solver/antares-8.6-solver
```

> NOTE: As you can see, you can use newer solver for older study version thanks to the solver retro-compatibility

#### **xpress_dir**

- **Type:** str
- **Default value:** None
- **Description:** Path towards your xpress_dir. Needed if you want to launch a study with xpress. If the environment
  variables "XPRESSDIR" and "XPRESS" are set on your local environment it should work without setting them.

#### **local_workspace**

- **Type:** Path
- **Default value:** `./local_workspace`
- **Description:** Antares Web uses this directory to run the simulations.

### **slurm** (`type: slurm`)

SLURM (Simple Linux Utility for Resource Management) is used to interact with a remote environment (for Antares it's
computing server) as a workload manager.

#### **local_workspace**

- **Type:** Path
- **Default value:** Path()
- **Description:** Path to the local SLURM workspace

#### **username**

- **Type:** String
- **Default value:** ""
- **Description:** Username for SLURM to connect itself with SSH protocol to computing server.

#### **hostname**

- **Type:** String
- **Default value:** ""
- **Description:** IP address for SLURM to connect itself with SSH protocol to computing server.

#### **port**

- **Type:** Integer
- **Default value:** 0
- **Description:**  SSH port for SLURM

Examples:

- Options to connect SLURM to computing server `prod-server-name` (production):

```
username: run-antares
hostname: XX.XXX.XXX.XXX
port: 22
```

- Options to connect SLURM to computing server `dev-server-name` (recette and integration):

```
username: dev-antares
hostname: XX.XXX.XXX.XXX
port: 22
```

#### **private_key_file**

- **Type:** Path
- **Default value:** Path()
- **Description:** SSH private key file. If you do not have one, you have to fill the `password` field.

#### **password**

- **Type:** String
- **Default value:** ""
- **Description:** SSH password for the remote server. You need it or a private key file for SLURM to connect itself.

#### **key_password**

- **Type:** String
- **Default value:** ""
- **Description:** An optional password to use to decrypt the key file, if it's encrypted

#### **default_wait_time**

> NOTE: Deprecated as the app is launched with wait_mode=false*

- **Type:** Integer
- **Default value:** 0
- **Description:** Default delay (in seconds) of the SLURM loop checking the status of the tasks and recovering those
  completed in the loop. Often used value: 900 (15 minutes)

#### **default_time_limit**

- **Type:** Integer
- **Default value:** 172800 (48 hours)
- **Description:** Default and maximum time limit for SLURM jobs (in seconds). If a job exceeds this limit, SLURM
  terminates it and marks it as failed.

#### **enable_nb_cores_detection**

- **Type:** Boolean
- **Default value:** false
- **Description:** Enables detection of available CPUs for the solver (Not implemented yet).

#### **nb_cores**

##### **min**

- **Type:** Integer
- **Default value:** 1
- **Description:** Minimum amount of CPUs to use when launching a simulation.

##### **default**

- **Type:** Integer
- **Default value:** 22
- **Description:** Default amount of CPUs to use when launching a simulation. The user can override this value in the
  launch dialog box.

##### **max**

- **Type:** Integer
- **Default value:** 24
- **Description:** Maximum amount of CPUs to use when launching a simulation.

#### **default_json_db_name**

- **Type:** String
- **Default value:** ""
- **Description:** SLURM local DB name. Often used value : `launcher_db.json`

#### **slurm_script_path**

- **Type:** String
- **Default value:** ""
- **Description:** Bash script path to execute on remote server.
    - If SLURM is connected to `prod-server-name` (*production*), use this path: `/applis/antares/launchAntares.sh`
    - If SLURM is connected to `dev-server-name` (*recette* and *integration*), use this
      path: `/applis/antares/launchAntaresRec.sh`

#### **partition**

- **Type:** String
- **Default value:** ""
- **Description:** SLURM partition name. The partition refers to a logical division of the computing resources
  available on a cluster managed by SLURM.
  - If not specified, the default behavior is to allow the SLURM controller
    to select the default partition as designated by the system administrator.

#### **antares_versions_on_remote_server**

- **Type:** List of String
- **Default value:** []
- **Description:** List of Antares solver versions available on the remote server. Examples:

```yaml
# example for launcher settings
launcher:
  default: local
  launchers:
    - id: local
      name: my_local
      type: local
      binaries:
        860: /home/jon/opt/antares-solver_ubuntu20.04/antares-8.6-solver
    - id: slurm
      name: my_slurm
      type: slurm
      local_workspace: /home/jon/Projects/antarest_data/slurm_workspace
      username: jon
      hostname: localhost
      port: 22
      private_key_file: /home/jon/.ssh/id_rsa
      key_password:
      default_wait_time: 900
      default_time_limit: 172800
      nb_cores:
        min: 1
        default: 20
        max: 24
      default_json_db_name: launcher_db.json
      slurm_script_path: /applis/antares/launchAntares.sh
      partition: calin1
      antares_versions_on_remote_server:
        - '610'
        - '700'
```

# Logging

This section sets the configuration for the application logs.

## **level**

- **Type:** String, possible values: "DEBUG", "INFO", "WARNING", "ERROR"
- **Default value:** `INFO`
- **Description:** The logging level of the application (INFO, DEBUG, etc.).

## **logfile**

- **Type:** Path
- **Default value:** None
- **Description:** The path to the application log file. An often-used value is `./tmp/antarest.log`.

## **json**

- **Type:** Boolean
- **Default value:** false
- **Description:** If `true`, the logging format will be `json`; otherwise, it is `console`.
    - `console`: The default format used for console output, suitable for Desktop versions or development environments.
    - `json`: A specific JSON format suitable for consumption by monitoring tools via a web service.

```yaml
# example for logging settings
logging:
  level: INFO
  logfile: ./tmp/antarest.log
  json: false
```

# root_path

- **Type:** String
- **Default value:** ""
- **Description:** The root path for FastAPI when the API is served behind a reverse proxy that adds a URL prefix for
  clients (for example `"/api"`). It does **not** add any prefix to the routes served by FastAPI itself (use
  `api_prefix` for that). See the [FastAPI behind a proxy documentation](https://fastapi.tiangolo.com/advanced/behind-a-proxy/).

```yaml
# example for root_path settings
root_path: "/api"
```

# api_prefix

- **Type:** String
- **Default value:** ""
- **Description:** URL prefix under which the application serves all API routes (for example `"/api"`). Useful in
  standalone deployments without a reverse proxy to expose the same URL paths as a proxied production setup.

```yaml
# example for api_prefix settings
api_prefix: "/api"
```

# desktop_mode

- **Type:** Boolean
- **Default value:** false
- **Description:** Enables desktop mode for local single-user installations. Restricts configured workspaces to
  `default` only, exposes local filesystem drives (or `/` on Linux) for browsing, and adapts background workspace
  scanning for desktop usage.

```yaml
# example for desktop_mode settings
desktop_mode: false
```

## `Extra optional configuration`

# debug

- **Type:** Boolean
- **Default value:** true
- **Description:** This flag determines whether the engine will log all the SQL statements it executes to the console.
  If you turn this on by setting it to `true`, you'll see a detailed log of the database queries.

```yaml
# example for debug settings
debug: false
```

# cache

## **checker_delay**

- **Type:** Float
- **Default value:** 0.2
- **Description:** The time in seconds to sleep before checking what needs to be removed from the cache.

```yaml
# example for cache settings
cache:
  checker_delay: 0.2
```

# tasks

## **max_workers**

- **Type:** Integer
- **Default value:** 5
- **Description:** The number of threads for Tasks in the ThreadPoolExecutor.

## **remote_workers**

- **Type:** List
- **Default value:** []
- **Description:** Example:

```yaml
# example for tasks settings
tasks:
  max_workers: 4
  remote_workers:
    - name: aws_share_2
      queues:
        - unarchive_aws_share_2
    - name: simulator_worker
      queues:
        - generate-timeseries
        - generate-kirshoff-constraints
```

> NOTE: these names are yours to choose, they only identify a remote worker and its queues. They are
> unrelated to the [`services`](#services) list of the `server` section, which takes the names of the
> application's own service modules.

# server

## **worker_threadpool_size**

- **Type:** Integer
- **Default value:** 5
- **Description:** The number of threads of the Server in the `ThreadPoolExecutor`.

## **services**

- **Type:** List of Strings
- **Default value:** []
- **Description:** Background services to run inside the application server. Possible values: `watcher`, `matrix_gc`,
  `auto_archiver`, `blob_gc`, `variable_view_gc`.

```yaml
#example for server settings
server:
  worker_threadpool_size: 5
  services:
    - watcher
    - matrix_gc
    - variable_view_gc
```

# redis

This optional section configures the Redis backend, used for the event bus, caching, and Celery maintenance tasks.
If omitted, Redis is disabled.

## **host**

- **Type:** String
- **Default value:** `localhost`
- **Description:** The Redis server hostname.

## **port**

- **Type:** Integer
- **Default value:** 6379
- **Description:** The Redis server port.

## **password**

- **Type:** String
- **Default value:** None
- **Description:** The Redis password.

```yaml
# example for redis settings
redis:
  host: localhost
  port: 9862
```

# celery

This optional section configures Celery for scheduled maintenance tasks (garbage collection, auto-archiving, workspace
scanning, disk usage monitoring, and launcher load caching).

If this section is omitted, `broker_url` and `result_backend` are automatically built from the `redis` section (using
Redis database `1`). If you add a `celery` section to override any setting, specify `broker_url` and `result_backend`
explicitly as well.

## **broker_url**

- **Type:** String
- **Default value:** `""` (or automatically derived from `redis` when the `celery` section is omitted)
- **Description:** Connection URL of the message broker used by Celery (for example `redis://localhost:6379/1`).

## **result_backend**

- **Type:** String
- **Default value:** `""` (or automatically derived from `redis` when the `celery` section is omitted)
- **Description:** Connection URL of the backend used to store Celery task results.

## **result_expires**

- **Type:** Integer
- **Default value:** 86400 (corresponds to 24 hours)
- **Description:** Time in seconds before stored Celery task results expire.

```yaml
# example for celery settings
celery:
  broker_url: "redis://localhost:6379/1"
  result_backend: "redis://localhost:6379/1"
  result_expires: 86400
```

# metrics

This section may be used to enable and export application metrics.
For now, only exposing metrics in prometheus format is supported.

## **prometheus**

- **Default value:** None (disabled)
- **Description:** Enable the exposition of metrics in prometheus format at the `/metrics/` endpoint.

### **multiprocess**

- **Type:** Boolean
- **Default value:** false
- **Description:** Required to gather metrics from multiple workers.
  If enabled, you **must** also define the environment variable `PROMETHEUS_MULTIPROC_DIR`,
  so that prometheus client can collect metrics from all workers.

```yaml
metrics:
  prometheus:
    multiprocess: true  # Enable prometheus multiprocess mode, to gather metrics from multiple workers.
```

# Environment Variables

In addition to the YAML configuration file, the following environment variables are used when running the application:

## **ANTAREST_CONF**

- **Description:** Path to the YAML configuration file. Required when running the production WSGI server (`gunicorn` /
  `antarest.wsgi`), Celery maintenance workers and beat scheduler, or Alembic database migrations.

## **ANTAREST_WORKER_ID**

- **Default value:** `0`
- **Description:** Integer identifier for each application worker process. Used to distinguish workers in logs,
  metrics, and per-worker SLURM working directories.

## **PROMETHEUS_MULTIPROC_DIR**

- **Description:** Directory path used to aggregate Prometheus metrics across worker processes. Required when
  `metrics.prometheus.multiprocess` is set to `true`.

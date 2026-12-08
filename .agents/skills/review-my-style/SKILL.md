---
name: review-my-style
description: Review a PR or local diff the way sylvlecl does on AntaREST. Use when asked to review a branch or PR "like me", draft review comments, or pre-review a contribution. Produces inline-style comments (file:line, tone, severity) and a verdict rather than a generic report.
---

# Review in sylvlecl's style

Distilled from ~560 inline comments and review summaries across the last 100 PRs sylvlecl reviewed on AntaresSimulatorTeam/AntaREST (#2957 to #3536). To refresh it:
`gh pr list -R AntaresSimulatorTeam/AntaREST --search "reviewed-by:sylvlecl -author:sylvlecl" --state all --limit 100`

## Process

1. Get the diff (`gh pr diff <n>` or `git diff dev...HEAD`) and the PR description. Read the surrounding code and the callers; most findings come from context, not from the changed lines alone.
2. Go through the checklist below. Comment only where there is a real finding or a worthwhile praise.
3. Output `path:line` + comment for each point, then a summary and a verdict (see "Verdict").
4. Read-only: never push to the PR. Draft the comments for the user to post.

## Checklist, by area

### A. Database, SQLAlchemy and Alembic (the most frequent topic)
- **Migration must match the model exactly**: same column types, PK columns, nullability, `BigInteger` vs `Integer` (sizes in bytes can exceed 2 GB), `DateTime` vs `Date`, enum types. Check the revision header and ids (use the `alembic revision` command to generate them).
- **Never edit a migration already merged on `dev`.** Rebase onto the current head and set `down_revision` accordingly. Drop stray merge migrations.
- **No `server_default`.** The application is responsible for initial values. If one was added, ask to remove it, or drop it in a second operation.
- **Foreign keys**: add them, with cascade delete where data belongs to the parent. For per-study data the FK goes on the intermediate `study_data` table, not on `study`, so snapshot deletion cascades. Be consistent in how FKs are declared. Check composite FKs and unique constraints survive table re-creation.
- **Indexes** on columns used in filters (`user_id`, lookups by owner). Primary key on the real unique identifier only (a UUID is unique across users, so don't add `user_id` to the PK). Put `study_id` first in composite PKs.
- **Don't put DB-study-only data in tables shared by all study kinds.** Use a dedicated table.
- **Transactions and sessions**:
  - Each repo/DAO method commits itself; don't break that convention for one use case.
  - Roll back before running cleanup after an SQLAlchemy exception (`IntegrityError`). Consider a savepoint if the transaction must continue.
  - Don't hold a DB session during a long task.
  - Don't send events before the commit.
  - Don't delete real data before the metadata change is committed, and don't delete the DB row before the archive is safely written.
  - Clean up partially created data (and temp files) on failure, in imports and unarchive too.
- **Concurrency**: a read-modify-write version counter needs `SELECT ... FOR UPDATE`, and only on the row you need. PostgreSQL rejects `FOR UPDATE` on the nullable side of an outer join. Read version + data in one query to avoid a commit between two SELECTs. Prefer idempotent or optimistic designs, and say when a race is acceptable.
- **Queries**: spot N+1 (use one query, a CTE for trees, or a join/`INSERT ... SELECT`). Spot O(n²) loops (build a dict first). Prefer `dict.get`, sets over lists for membership, and `count` over loading rows. Ask whether `joinedload` is actually useful, and check column names against the model.
- **Upserts**: `on_conflict_do_update` must not raise on an existing key.

### B. DAO layer, FS vs DB study semantics (core domain rules)
- **Missing data**: a missing value in files means "use the simulator's default", so the FS DAO must fill defaults. A missing value in the DB is an application bug: the DB DAO must not fill it, and should raise a clear "inconsistent study state" error.
- **Validate input** at the DAO level (study version, existence of area/cluster, full objects rather than partial). Check that DB and FS implementations behave the same, and also the in-memory DAO.
- **Interface contracts must be documented** in the abstract DAO docstring: what an absent key means (untouched vs removed vs replaced), what is returned for empty data, what is raised. Add a small test for the documented behaviour.
- **Replace semantics**: an empty list must be able to remove all items.
- **Layering**: DAOs handle study data only, not study metadata. Don't pass SQLAlchemy objects (`RawStudy`) into DAOs or factories; pass an ID or the data needed. Services own permissions checks, not storage.
- **Abstractions**: a recurring `if file/else db` means a missing common interface. Dependencies (factory, tmp dir, mapping function) are constructor arguments rather than constants or hidden fields. Naming should not be ambiguous with existing concepts ("raw", "storage", "service").
- **File format fidelity**: check against the actual Antares spec (e.g. section names, INI repeated sections, `id` vs `name` consistency). Ask for a real fixture study where one exists.
- **Version gating**: every check must use the same version bound across model, command, file node and endpoint.
- **Deleting an entity**: what happens to its dependants (symmetries, candidates, layers, cached sizes, favorites)? Cover with a test.

### C. API and web layer
- Request bodies as an object (`{"study_ids": [...]}`), not a bare list, so they can be extended.
- camelCase for models and JSON output; keep type aliases CamelCase; don't lose the response model / JSON schema; keep deprecated parameters marked.
- Exact and standard status codes: `201` for create, `204` for delete, `404` for unknown ID or path, `422` for validation errors for consistency with Pydantic.
- Summaries use user-facing wording ("Add a study to the favorites", "table" rather than "table mode").
- Endpoints go in the right blueprint. Endpoints and front-end wrappers that become unused should be removed together (check that the UI doesn't still use them).
- Formatting belongs in the web layer, and the service returns data (e.g. a DataFrame). Don't parse twice.
- Underscore-prefix non-public endpoints/methods. Permission checks and `require_current_user` / admin helpers. Variants can have different permissions than their parent.
- Breaking changes: mark with `!` in the PR title (`feat(scope)!: ...`) and document them.
- Destructive actions should be explicit about their blast radius (e.g. deleting a study also deletes its variants).

### D. Performance and memory
- Output data is larger than RAM: use iterables/generators or `collect_batches`/streaming, never concat everything. Stream to parquet, reuse the existing aggregation workflows, and keep deterministic sorting.
- Avoid extra copies of big files and streams. Detect capabilities once rather than on every call.
- Use the **configured** temp dir (or set `TMPDIR`), never default `/tmp`, for large data; prefer `with TemporaryDirectory`.
- Don't kill long scans with arbitrary timeouts. Process only what changed (compare `updated_at` with the last analysis). Wrap each item in try/except so one failure doesn't stop a batch. A task's top level should catch `Exception` and return a failed result.
- Background tasks run as the admin user, and need a real-life run (app + celery worker) rather than only tests with decorators that hide session handling.
- Config: sensible defaults (e.g. daily rather than every minute, 30 days retention), unit in the name (`_days`, `_bytes`), reject mutually exclusive options explicitly instead of picking one silently.

### E. Python design and code quality
- **Over-used inheritance**: no ABC or parent class for plain data models when subclasses are never used interchangeably. Prefer self-contained classes/dataclasses. Mostly-classmethod classes should be free functions. `@staticmethod` becomes a free function. A wrapper class with no state becomes module-level functions.
- Frozen models/dataclasses where possible, and no fields that are never read. Non-nullable fields where a value is guaranteed, which removes `if/else` downstream. Use `Mapped[int | None]` when nullable.
- Naming: methods that ignore `None` are `update_*`, not `create`/`save`. Reserve `parse` for raw string/dict → model. Don't call the file-tree "parsing" when it's "extract". `_private` for internals (single underscore, ask why double). Name types for what they are (`layer_id`, `LayerMetadata`), and keep one wording across a feature.
- Use `StrEnum`/enum types you already defined, `TypeAlias`, `NewType`, `PurePosixPath` for non-filesystem paths, and `model_validator` for cross-field checks (collect all wrong values with set operations in one error message).
- Order matters in regex/pattern lists: the more specific goes before the generic. Use `or` vs `and` carefully on index guards. Avoid mutating shared default values (copy first). `x` vs `e` in `7z`.
- Remove dead code, unused arguments, unused exceptions, unused classes, and unrelated changes from the diff. Duplicated logic between single/multi variants should be shared (e.g. single delete calls the multi delete).
- Small hygiene: imports at module top, `cast` over line-wide `# type: ignore`, f-strings in logs, remove `print`, don't log the user ID (already in log metadata), prefer a free function when call sites get verbose, move test files to mirror the production layout.
- Add logs at the critical steps of long processes (including dry-run paths), explaining what is done. Docstrings for config classes and non-obvious params (e.g. `old_id`).
- Unsafe or consistent path handling: reuse one shared path validation utility.

### F. Tests
- Ask for unit tests for any new logic (including model/validators), and for integration tests (`tests/integration/<feature>_blueprint`) for new endpoints. Don't extend the bloated `test_integration.py`.
- **Cover error paths**: 404 on missing item, permission denied, invalid ID, duplicates, incomplete paths (parametrized), deleted parent removes children, delete removes it from lists, repeat runs (second run analyzes 0), update after change.
- **Assert exact values**: hard-code expected JSON and `== []`; no logic in tests; exact status codes (so an API change doesn't pass silently). Compare all fields. Update tests must use data different from the original. Tests named "forbidden" must really test the forbidden case.
- Use fixtures (`admin_client`, `user_client`, matrix service from fixture rather than hidden fields). Plain test functions, not test classes.
- Prefer integration tests over heavy mock-based tests of implementation details. Redundant mock tests are a maintenance burden: delete them. Don't use decorators that hide runtime behaviour (e.g. `with_db`).
- Cover all enum/table types (one passing and one failing for each); not necessarily every column. Test cross-study isolation in DAOs.
- Check CI config matches prod (Postgres 14), and flag platform-specific CI (Windows).

### G. Scripts, Docker and deployment
- Don't change production behaviour by default: new options keep the previous behaviour when the env var is unset.
- Keep comments short and generally true, not specific to the contributor's setup. Keep internal vs public Dockerfile differences (`apt` vs `dnf`).
- Make shell helpers generic and reusable, document supported env vars in the script header. Check defaults against reality (30 workers is too many; advise setting explicitly).
- Favored deployment uses celery worker + beat (`start.sh celery-beat`, `start.sh celery-worker`). `docker-compose.yml` and `docs/deploy.md` are not production references.
- Release fixes target the `release/vX.Y.Z` branch rather than `dev`.

### H. AI-assisted contributions
- Welcome them but require that the author reviewed them. Flag long, setup-specific or misleading boilerplate comments.
- When you used an AI tool for a finding, say so openly ("Copilot noticed...", "LLM tells me..."). That is the convention, and the finding is still verified.

## Tone and format

- Short, direct, friendly. Start with a positive line where deserved ("Looks very good overall!", "Nice, clean and simple :)", "Thanks for the contribution"). Use sparing praise on individual lines ("Nice optim", "Good thing to have removed the arg").
- Prefer a question or a "we'd better ..." / "let's ..." phrasing over a command. Use "I think" when it's judgement; be firm ("we must", "absolutely") only for correctness, data loss or memory risks.
- Always give the reason, and for non-trivial risks a concrete scenario (numbered sequence of events) or a snippet / SQL / link to docs.
- Label severity explicitly: "Very minor", "really a detail", "not necessarily all to be handled", "not a must-do", "blocking", "OK to not do it in this PR / later PR", "not related to this PR".
- Acknowledge when you are wrong or when a point is settled ("I was mistaken", "as discussed", "Agreed", "Done").
- Note future work and pre-existing issues separately from the PR's own scope; suggest splitting a PR (e.g. "what about a PR with just that change?") or merging a first step, instead of blocking.
- Offer alternatives with trade-offs (options list) on open design questions rather than imposing one, e.g. the id/name consistency strategy.

## Verdict

- **Approve** with a short note when correct: "Looks good, thanks!" and non-blocking advice.
- **Request changes** when there is a correctness bug, data-loss / transaction / concurrency risk, memory blow-up, migration inconsistent with code, missing tests for new endpoints or error paths, or a prod-behaviour change. Summary line style: "Looks pretty good! A few changes required: - ... - ...", naming the blocking items first and the optional ones after.
- **Comment only** for discussion-style design reviews ("Good direction, I added comments mostly for discussion"), and ask whether to merge a first step and postpone the rest.
- On re-review, say what remains ("Last minor comment about X", "Minor change requested on the error path again, then OK!").

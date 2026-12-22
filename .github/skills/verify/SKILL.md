---
name: verify
description: Drive the real Antares Web (AntaREST) app — FastAPI backend on :8080 + React/Vite UI on :3000 — from an empty data dir with a seeded study, exercise features through headless Chrome, and capture screenshots plus API/DB evidence. Use to prove a backend or webapp change works end to end.
---

# Verify Antares Web

Surface: web UI (`webapp/`) backed by the REST API (`antarest/`). Auth is disabled in the generated config (`security.disabled: true`), so there is no login.

All scripts are in `.github/skills/verify/scripts/`; run them from the repo root. Scratch state lives in `$VERIFY_DIR` (default `/tmp/antares-verify`); evidence in `$VERIFY_DIR/evidence/<proof-name>/`.

## Isolation limits

Backend port **8080** is hardcoded in `antarest/main.py` and in the Vite proxy (`webapp/vite.config.ts`); the UI port **3000** is `strictPort`. Only one stack can run per machine. `up.sh` refuses to start if either port is held by something it did not start. Never kill a foreign owner; ask the user.

## Launch

```bash
.github/skills/verify/scripts/pw-install.sh   # once: playwright-core in /tmp/antares-verify-tools (uses system /usr/bin/google-chrome; override with CHROME=)
.github/skills/verify/scripts/up.sh
```

`up.sh` wipes scratch (except evidence), writes a config pointing at scratch dirs (SQLite, tmp, matrices, workspaces), copies `examples/studies/STA-mini` into the `studies` workspace, starts the backend (`uv run python antarest/main.py -c ... --auto-upgrade-db --no-front`) and `npm run dev` in `webapp/`, then waits until `/health`, Vite, **and** `STA-mini` in `/v1/studies` are all ready (first start takes ~30–60 s: Alembic migrations + scan). Prints `ready: ...`. Logs: `$VERIFY_DIR/backend.out`, `front.out`, `antarest.log`.

## Doctor

`scripts/doctor.sh` (read-only): PIDs alive, `/health`, scratch DB serves STA-mini, Vite proxies the API, Chrome present, prints server version. Run it first whenever a drive misbehaves. Any `FAIL` → `down.sh` then `up.sh`. Note the UI serves your working tree via HMR, but the backend does not reload: restart the stack after backend edits.

## Drive

Write a Node scenario importing the helper and run it with `node`:

```js
import { withPage } from "<repo>/.github/skills/verify/scripts/pw.mjs";
await withPage("my-proof", async ({ page, shot }) => { await page.goto("/studies"); await shot("list"); });
```

`withPage` gives a Playwright `page` (baseURL `:3000`), numbered screenshots (`shot(label)`), prints console errors, and screenshots `FAILURE` on throw. Working scenario: `scenarios/create-study.mjs`. Per-feature recipes and selectors are in `features/README.md`; cover every mapped feature relevant to your change, not just the first.

Stable handles in this UI: `getByRole("button", { name: "Create", exact: true })` (plain `Create` also matches "Create new folder"), `getByRole("dialog")`, form inputs by accessible name (`Study name`), study rows by text, routes (`/studies`, `/studies/<uuid>`, `/tasks`, `/data`, `/settings/*`). Direct API for state checks: `curl localhost:8080/v1/studies`, Swagger at `/docs`.

## Evidence

Proof = real UI path (no store/setter shortcuts), screenshots of the action *and* resulting state, plus a side-effect check outside the UI (API response, files under `$VERIFY_DIR/internal|studies`, DB `$VERIFY_DIR/database.db`, `backend.out`). Report console errors the helper prints (existing noise: MUI "empty string href" warning, Tabs `value` warning on `/settings/*`). Artifacts survive `down.sh`.

## Cleanup

```bash
.github/skills/verify/scripts/down.sh
```

Kills only the process groups recorded in `$VERIFY_DIR/pids`; warns if a port is still bound. Evidence is kept in `$VERIFY_DIR/evidence`. Run it after failed attempts too.

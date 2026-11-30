# Verification skill summary

The `verify` skill is written and was run end to end. A full cycle of up, doctor, one drive and down succeeded, with ports freed and the evidence still on disk.

It lives in `.github/skills/verify/`, because Copilot reads project skills from `.github/skills/` rather than `.claude/skills/`. It is untracked and nothing is committed.

- **Launch** (`scripts/up.sh`): starts from an empty scratch data dir (`/tmp/antares-verify`, SQLite, auth off) with `STA-mini` seeded. It starts the backend on :8080 and Vite on :3000, and is ready once the API, the UI and the seeded study all respond. It refuses to start if either port is held by something it didn't start.
- **Doctor** (`scripts/doctor.sh`): read-only check of the processes, API health, scratch DB, UI proxy and Chrome.
- **Drive** (`scripts/pw.mjs`, `scripts/pw-install.sh`): a Playwright helper that drives system Chrome and takes numbered screenshots. `scenarios/create-study.mjs` is the proven scenario.
- **Cleanup** (`scripts/down.sh`): kills only the PIDs `up.sh` recorded, and keeps the evidence.
- **Feature map** (`features/`): an index plus create study, browse and open studies, tasks, and maintenance settings.

## Notes

- **Port limit:** both ports are hardcoded (8080 in `antarest/main.py` and the Vite proxy, 3000 as `strictPort`), so only one stack can run per machine. The skill says so.
- **Teardown bug found and fixed:** the first `down.sh` left the Vite process running, so `up.sh` now records the actual listener PIDs and `down.sh` kills those.
- **Create study:** the dialog doesn't navigate after Save. Success means the study appears in the managed list, and the scenario checks that.
- **Unproven map entries:** only create study was driven end to end. Tasks and maintenance are screenshotted only, and their `Gotchas` say so.

Run `/maintain-verification-skill` when you want to keep the map in step with app changes.

# Antares Web verification map

Maintained source for verifying user-facing behavior of the Antares Web UI. Read this index, then use the matching feature file as the recipe.

## Baseline preconditions

- Stack started by `scripts/up.sh` (UI `http://localhost:3000`, API `http://localhost:8080`, scratch `/tmp/antares-verify`). Run `scripts/doctor.sh` and require all `OK`.
- Seed: one disk study `STA-mini` (v7, workspace `studies`, 4 areas, 3 links). Auth disabled, user is `admin`.
- Never drive a stack this run did not start.

## Driving conventions

- Playwright through `scripts/pw.mjs` (`withPage(name, fn)`); scenarios live in `scenarios/`.
- Prefer ARIA roles/accessible names. `Create` needs `exact: true`.
- The studies tree opens on the **managed** root; seeded `STA-mini` is under **Disk studies → `studies`** (click the text `studies` in the left tree).
- Study creation does not navigate; the study appears in the managed list.

## Proof and skip reporting

- Screenshot the action and the resulting state; add a side-effect check (API `/v1/studies`, files in scratch dirs, `backend.out`).
- Report an unreachable path with the attempted step and unmet precondition; do not substitute another path.

## Features

- [Create a study](./create-study.md) — dialog, list appearance, open, API side effect. Scenario: `scenarios/create-study.mjs` (proven).
- [Browse and open studies](./browse-studies.md) — managed vs disk trees, list/grid, open a study.
- [Tasks](./tasks.md) — jobs/tasks page.
- [Maintenance settings](./maintenance.md) — maintenance mode message.

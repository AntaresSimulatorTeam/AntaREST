# Maintenance settings

An admin configures global maintenance mode and broadcasts an informational banner message to connected users in Settings.

## Sub-features

- `maint-open` opens the Maintenance settings page.
- `maint-save` saves and broadcasts an informational message (with `MessageInfoDialog` popup) and restores it.
- `maint-lockout` (`verified-unreachable` for non-admin vs admin distinction under `security.disabled: true`) toggles global maintenance mode to lock non-admin users behind the maintenance screen while letting admins continue.

## How to get to it (user POV)

- Sidebar `Settings` → `/settings/maintenance`. (`Maintenance` is an admin-gated tab; under `security.disabled: true`, `state.auth.user` is `undefined`, so only `General`, `Tokens`, `About` tabs render and `/settings/maintenance` is reached directly.)

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open.** `page.goto("/settings/maintenance")`; page shows a `Maintenance mode` toggle (`getByRole("switch", { name: /Maintenance mode/i })`), a `Message` textbox (`getByRole("textbox", { name: /^Message$/i })`), and a `Save` button (disabled until dirty).
- **Save.** Fill `Message`, click `Save`, dismiss the `"Information"` dialog that pops up (`getByRole("dialog").getByRole("button", { name: /^OK$/i })`), then confirm with `curl localhost:8080/v1/core/maintenance/message` and by reloading `/settings/maintenance` (dismissing the dialog again).
- **Restore.** Clear `Message` and click `Save` (or `curl -X POST -H "Content-Type: application/json" -d '""' localhost:8080/v1/core/maintenance/message`), then confirm `GET /v1/core/maintenance/message` returns `""`.

## Gotchas

- Under `security.disabled: true`, `user` is `undefined`, so saving a non-empty `Message` immediately opens an `"Information"` modal (`MessageInfoDialog`) via WebSocket (and again on page reload); dismiss it with `OK` before interacting with the form underneath.
- Do **not** toggle `Maintenance mode` ON under `security.disabled: true` unless you also reset it via `curl -X POST "localhost:8080/v1/core/maintenance?maintenance=false"`, as it immediately locks the UI behind the maintenance screen.
- Testing admin bypass vs non-admin lockout (`maint-lockout`) requires `security.disabled: false` with separate admin and non-admin accounts.
- The MUI "Tabs value invalid" console warning is pre-existing on `/settings/maintenance` when `security.disabled: true` because no visible tab matches the route.
- Maintenance state persists in the scratch DB only, which `up.sh` wipes on a fresh start.

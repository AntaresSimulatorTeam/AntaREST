# Maintenance settings

An admin sets a maintenance-mode message in Settings.

## Sub-features

- `maint-open` opens the Maintenance settings.
- `maint-save` saves a message.

## How to get to it (user POV)

- Sidebar `Settings` → `/settings/maintenance` (tabs shown: General, Tokens, About; Maintenance is a direct route).

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Open.** `page.goto("/settings/maintenance")`; page shows `Maintenance mode`, a `Message` field and `SAVE`.
- **Save.** Fill `Message`, click `SAVE`, then confirm with `curl localhost:8080/v1/core/maintenance/message` (verify the endpoint in `antarest/core/maintenance/web.py`).

## Gotchas

- Opened and screenshotted only; the save path is unverified. The MUI "Tabs value invalid" console warning is pre-existing on this route.
- Restore the message afterwards: maintenance state persists in the scratch DB only, which `up.sh` wipes.

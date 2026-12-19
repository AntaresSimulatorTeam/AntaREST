# Users, groups, and API tokens settings

Site admins and group admins manage local user accounts, groups, group-role assignments, and long-lived API bot tokens under Settings.

## Sub-features

- `settings-users-crud` searches, creates (with password complexity & group roles), edits permissions for, and deletes local users (`/settings/users`).
- `settings-groups-crud` searches, creates, edits member roles for, and deletes groups (`/settings/groups`).
- `settings-tokens-crud` searches, creates (with one-time copyable JWT secret), inspects, and revokes API bot tokens (`/settings/tokens`).

## How to get to it (user POV)

- Sidebar `Settings` → `Users` (`/settings/users`, site admin tab), `Groups` (`/settings/groups`, site/group admin tab), `Tokens` (`/settings/tokens`, web mode only).

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Users.** `page.goto("/settings/users")`, click `getByRole("button", { name: /create/i }).first()`. Fill `Username`, `input[name="password"]`, and `input[name="confirmPassword"]` (must meet password complexity, e.g. `VerifyPass1!`), submit. New user appears in the list; confirm in `GET /v1/users` and clean up via `DELETE /v1/users/<id>`.
- **Groups.** Create a group + assign a role (`POST /v1/groups`, `POST /v1/roles`) or use `Create` when authenticated as site admin; visit `page.goto("/settings/groups")` and verify the group name renders. Clean up via `DELETE /v1/groups/<id>`.
- **Tokens.** `page.goto("/settings/tokens")`, click `getByRole("button", { name: /create/i }).first()` to open `CreateTokenDialog`, screenshot.
- **Side effect.** `GET /v1/users`, `GET /v1/groups?details=true`, and `GET /v1/bots` reflect created/deleted entities.

## Gotchas

- Under `security.disabled: true`, `state.auth.user` is `undefined`: the `Users` and `Groups` tabs are hidden in the Settings tab bar (navigate directly to `/settings/users` and `/settings/groups`, which emits the pre-existing MUI `Tabs value invalid` warning), and the `Create` group button on `/settings/groups` is hidden because `isAuthUserAdmin` is `false`.
- `GET /v1/groups?details=true` (used by `/settings/groups`) only returns groups that have at least one role/user assigned, and the UI filters out the reserved `admin` group and `admin` username.
- Full RBAC enforcement (testing non-admin role scoping or bot token authentication) requires `security.disabled: false`.

# Study debug file explorer

Users inspect the raw file tree of a filesystem-backed study (viewing folders, JSON, text, and matrices) and create folders, upload files, or delete files/folders within the editable `user/` subtree.

## Sub-features

- `debug-browse` navigates the raw study tree (`SimpleTreeView`) and previews folders, JSON, text, and matrix files.
- `debug-user-edit` creates subfolders (`CreateFolderDialog`), uploads/replaces files, and deletes items inside `user/` (excluding `user/expansion/`).

## How to get to it (user POV)

- `/studies/<uuid>/explore/debug` (`Debug` tab in Study Explore).

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; an unarchived filesystem-backed managed study.

- **Browse root.** `page.goto("/studies/<uuid>/explore/debug")`, wait for `page.getByRole("treeitem", { name: "user" }).first()`, screenshot.
- **Create folder under `user/`.** Click `getByRole("treeitem", { name: "user" }).first()`, click `getByRole("button", { name: /new folder|create folder/i }).first()`, fill folder name in `getByRole("dialog").getByRole("textbox").first()`, click `Create`/`Save` while awaiting `PUT /raw`. New folder name appears in the folder view; screenshot.
- **Side effect.** `GET /v1/studies/<uuid>/raw?path=user` includes the created folder key.

## Gotchas

- The `Debug` tab is only rendered for `filesystem`-backed studies (hidden and throws on `database`-backed studies).
- Editing (`New folder`, `Upload file`, `Delete`) is only enabled when `!study.archived` and the selected path is inside `user/` (excluding `user/expansion/`).
- Root entries `Desktop`, `study`, and `logs` are intentionally omitted from the tree, and matrices inside `output/` render as plain text.

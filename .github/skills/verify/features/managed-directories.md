# Managed directories

Users organize managed studies into virtual directories in the left Studies tree, creating root or nested folders, renaming them inline, starring them as favorites, and deleting empty folder trees.

## Sub-features

- `dir-create` creates a root managed directory or nested subdirectory inline (`Enter` to save, `Escape` to cancel).
- `dir-rename` renames a directory inline from its hover actions.
- `dir-delete` deletes an empty directory (or empty subtree) after confirming in `DeleteDirectoryDialog`.
- `dir-favorite` stars/unstars a directory so it appears in the sidebar `Favorites` menu.

## How to get to it (user POV)

- `/studies` → left pane `Managed Studies` section → `+` (`Create new folder`) header icon, or hover a folder row for Favorite / Add subdirectory / Rename / Delete icons.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`.

- **Create.** `page.goto("/studies")`, click `page.getByRole("button", { name: /create new folder/i })`, type name into `page.locator("input:focus")`, press `Enter`. `page.getByRole("treeitem", { name: "verify-dir" })` appears.
- **Rename.** Hover the treeitem, click `dirItem.locator('[data-testid="EditIcon"]')`, fill the new name into `page.locator("input:focus")`, press `Enter`. Updated treeitem appears.
- **Delete.** Hover the renamed treeitem, click `locator('[data-testid="DeleteIcon"]')`, confirm in `getByRole("dialog").getByRole("button", { name: /delete|confirm|yes|ok/i })`. Treeitem detaches.
- **Side effect.** `GET /v1/directories` contains the created/renamed directory and removes it after deletion.

## Gotchas

- The per-node hover action `IconButton`s (`CreateNewFolderIcon`, `EditIcon`, `DeleteIcon`) do not have `aria-label` or tooltips; locate them via `[data-testid="EditIcon"]` / `[data-testid="DeleteIcon"]` / `[data-testid="CreateNewFolderIcon"]` scoped inside the hovered `treeitem`.
- Directory deletion fails if the directory or any subdirectory still contains studies.

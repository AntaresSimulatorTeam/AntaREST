# Study home, notes, and variants

Each study has an overview page displaying metadata, breadcrumbs, rich-text notes, area/link/disk-usage stats, simulation job history, an interactive SVG variants tree, variant creation, and a slide-out Variant Commands drawer.

## Sub-features

- `study-home-header` shows directory breadcrumb, metadata tooltip, version/tag chips, Favorite toggle, Copy ID, and `FreezeStudy` blocking progress overlay during upgrades or TS generation.
- `study-home-notes` views and edits rich-text study notes via `NoteEditorModal` (Draft.js XML).
- `study-home-variants-tree` renders the SVG variant hierarchy and navigates between reference and variant nodes on click.
- `study-home-create-variant` creates a child variant from any node in a managed, unarchived study (`CreateVariantDialog`).
- `study-home-commands-drawer` opens the right-hand `CommandsDrawer` on variant studies to inspect, generate (apply), import/export JSON, delete, or clear variant commands.

## How to get to it (user POV)

- Click any study title on `/studies` → `/studies/<uuid>`.
- Notes `Edit` button, `Create new variant` button, SVG `VariantsTree` nodes, and (on variant studies) header `History` icon (`HistoryOutlinedIcon`).

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK`; an unarchived managed study exists.

- **Open home.** Navigate to `/studies/<uuid>` and wait for `page.getByRole("link", { name: /^Explore$/i })`.
- **Edit notes.** Click `page.getByRole("button", { name: /^Edit$/i })`, click `getByRole("dialog").locator('[contenteditable="true"]')`, type text, click `Save`. Saved text renders in the Notes panel.
- **Create variant.** Click `page.getByRole("button", { name: /create new variant/i })`, fill `getByRole("dialog").getByRole("textbox", { name: /new variant/i })`, click `Save`. URL navigates to `/studies/<variant-uuid>`.
- **Commands drawer.** On the variant study, click `page.locator('[data-testid="HistoryOutlinedIcon"]')`; right-hand drawer opens showing commands (or empty state), `Generate`, Import, Export, and Clear controls.
- **Side effect.** `GET /v1/studies/<uuid>/comments` contains the updated notes; `GET /v1/studies/<uuid>/variants` lists the new variant node; `GET /v1/studies/<variant-uuid>/commands` returns the command list.

## Gotchas

- Wait for `getByRole("link", { name: /^Explore$/i })` rather than `getByText(studyName).first()`, because the sidebar's collapsed/hidden Favorites section can contain an invisible copy of the study name first in the DOM.
- In `CreateVariantDialog`, the name input's accessible name is `"New variant"` (not `"Name"`).
- `Create new variant` is only available on managed, unarchived studies; external disk studies show `Copy to database` instead.
- `HistoryOutlinedIcon` (Commands Drawer) is only rendered when `study.type === "variantstudy"`.

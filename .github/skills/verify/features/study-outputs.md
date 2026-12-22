# Study outputs and results viewer

Users browse simulation outputs and running jobs for a study, manage outputs (archive, unarchive, download, delete, logs, Digest), and explore output results across Areas, Links, and Synthesis views.

## Sub-features

- `outputs-list` lists running jobs and completed simulation outputs with Archive, Unarchive, Download, Logs, Digest, and Delete actions.
- `outputs-viewer` opens an unarchived output (`/outputs/$outputId`) to explore `Areas`, `Links`, and `Synthesis` (`Areas synthesis`, `Links synthesis`, `Digest`, `Thermal synthesis`) with MC mode (`Synthesis`/`mc-all`, `Year by year`/`mc-ind`, `Variable per variable`), DataType, Frequency, column filters, and export/download.

## How to get to it (user POV)

- `/studies/<uuid>/explore/outputs` → click an unarchived output name → `/studies/<uuid>/explore/outputs/<outputId>`.

## Driving it with Playwright (`scripts/pw.mjs`)

Preconditions: doctor all `OK` (seed `STA-mini` includes two real outputs: `20201014-1427eco` and `20201014-1422eco-hello`).

- **Outputs list.** `page.goto("/studies/<sta-mini-id>/explore/outputs")`, wait for `page.getByText("20201014-1427eco").first()`, screenshot.
- **Output detail.** Click `20201014-1427eco`; URL matches `/explore/outputs/20201014-1427eco`. Wait for `getByRole("tab", { name: /areas/i })`, switch through `Links` and `Synthesis` tabs, screenshot each.
- **Side effect.** `GET /v1/studies/<sta-mini-id>/outputs` returns both `20201014-1427eco` and `20201014-1422eco-hello`.

## Gotchas

- Seed outputs on `STA-mini` are minimal and may return `404` / `No data` for some default area/frequency matrix combinations; assert the viewer tabs (`Areas`, `Links`, `Synthesis`) and toolbar render rather than assuming every default matrix file exists.
- `Download` and `Logs` actions on the outputs list require an associated launcher job record (absent on pre-seeded disk outputs).
- Archived outputs have their title link disabled until unarchived.

// Proof: create a managed study through the UI, then verify the side effect via the API.
// Run: node .github/skills/verify/scenarios/create-study.mjs
import { withPage, API_URL } from "../scripts/pw.mjs";

const NAME = `verify-${Date.now()}`;

await withPage("create-study", async ({ page, shot }) => {
  await page.goto("/studies");
  await page.getByRole("button", { name: "Create", exact: true }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("textbox", { name: "Study name" }).fill(NAME);
  await shot("dialog-filled");
  await dialog.getByRole("button", { name: "Save" }).click();

  // Success = the study shows up in the managed list (the dialog does NOT navigate), then opens from it.
  await page.getByText(NAME).first().waitFor({ timeout: 60_000 });
  await shot("listed");
  await page.getByText(NAME).first().click();
  await page.waitForURL(/\/studies\/[0-9a-f-]{36}/, { timeout: 60_000 });
  await shot("study-opened");

  // Side effect: the API lists it as a managed study.
  const studies = await (await fetch(`${API_URL}/v1/studies`)).json();
  const created = Object.values(studies).find((s) => s.name === NAME);
  if (!created) throw new Error(`study ${NAME} not returned by /v1/studies`);
  console.log(`OK: ${NAME} -> id=${created.id} workspace=${created.workspace} managed=${created.managed}`);
});

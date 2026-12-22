// Shared Playwright helper. Usage from a scenario file (run with `node <file>.mjs`):
//   import { withPage } from "<skill>/scripts/pw.mjs";
//   await withPage("my-proof", async ({ page, shot }) => { await page.goto("/studies"); await shot("list"); });
// Uses system Chrome (CHROME env to override) and playwright-core installed by scripts/pw-install.sh.
import { createRequire } from "node:module";
import { mkdirSync, rmSync } from "node:fs";

const TOOLS = process.env.VERIFY_TOOLS ?? "/tmp/antares-verify-tools";
const { chromium } = createRequire(`${TOOLS}/`)("playwright-core");
const VERIFY_DIR = process.env.VERIFY_DIR ?? "/tmp/antares-verify";

export const BASE_URL = "http://localhost:3000";
export const API_URL = "http://localhost:8080";

export async function withPage(name, fn) {
  const dir = `${VERIFY_DIR}/evidence/${name}`;
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const browser = await chromium.launch({
    executablePath: process.env.CHROME ?? "/usr/bin/google-chrome",
    headless: true,
  });
  const context = await browser.newContext({ baseURL: BASE_URL, viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  const consoleErrors = [];
  page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
  page.on("pageerror", (e) => consoleErrors.push(String(e)));
  let n = 0;
  const shot = (label) => page.screenshot({ path: `${dir}/${String(++n).padStart(2, "0")}-${label}.png` });
  try {
    await fn({ page, shot, dir, consoleErrors });
  } catch (e) {
    await shot("FAILURE").catch(() => {});
    throw e;
  } finally {
    console.log(`evidence: ${dir}`);
    if (consoleErrors.length) console.log("console errors:\n" + consoleErrors.join("\n"));
    await browser.close();
  }
}

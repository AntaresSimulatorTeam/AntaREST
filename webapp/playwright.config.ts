/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import { defineConfig, devices } from "@playwright/test";
import { E2E_ENV } from "./e2e/env";

const isCI = !!process.env.CI;

const browserUse = {
  ...devices["Desktop Chrome"],
  viewport: { width: 1440, height: 900 },
  storageState: E2E_ENV.authStatePath,
};

export default defineConfig({
  testDir: "e2e",
  fullyParallel: true,
  // Cap concurrency to avoid overwhelming the single SQLite backend on high-core machines
  workers: 4,
  forbidOnly: isCI,
  retries: isCI ? 2 : 0,
  reporter: isCI ? [["list"], ["html", { open: "never" }]] : "list",
  use: {
    baseURL: E2E_ENV.baseUrl,
    trace: "on-first-retry",
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: "uv run python scripts/e2e_backend.py",
      cwd: "..",
      url: `${E2E_ENV.apiUrl}/health`,
      timeout: 120_000,
      reuseExistingServer: !isCI,
      env: {
        E2E_BACKEND_PORT: String(E2E_ENV.backendPort),
        E2E_ADMIN_PWD: E2E_ENV.adminPassword,
        ...(E2E_ENV.dataDir && { E2E_DATA_DIR: E2E_ENV.dataDir }),
      },
    },
    {
      // CI serves the production build (`npm run build` must run first)
      command: isCI ? "npm run preview" : "npm run dev",
      url: E2E_ENV.baseUrl,
      timeout: 60_000,
      reuseExistingServer: !isCI,
      env: {
        VITE_PORT: String(E2E_ENV.frontendPort),
        VITE_BACKEND_URL: E2E_ENV.apiUrl,
      },
    },
  ],
  projects: [
    { name: "setup", testMatch: /auth\.setup\.ts/ },
    {
      name: "chromium",
      testIgnore: [/\.serial\.spec\.ts$/],
      use: browserUse,
      dependencies: ["setup"],
    },
    {
      // Specs mutating global state (e.g. maintenance mode) run alone, after all parallel specs
      name: "chromium-serial",
      testMatch: /\.serial\.spec\.ts$/,
      fullyParallel: false,
      workers: 1,
      use: browserUse,
      dependencies: ["chromium"],
    },
  ],
});

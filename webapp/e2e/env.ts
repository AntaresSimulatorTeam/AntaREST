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

const backendPort = Number(process.env.E2E_BACKEND_PORT) || 18080;
const frontendPort = Number(process.env.E2E_FRONTEND_PORT) || 13000;

export const E2E_ENV = {
  backendPort,
  frontendPort,
  apiUrl: `http://127.0.0.1:${backendPort}`,
  baseUrl: `http://localhost:${frontendPort}`,
  adminUsername: "admin",
  adminPassword: process.env.E2E_ADMIN_PWD || "admin-e2e-password",
  // Lets parallel runs use separate backend data and auth state (defaults match scripts/e2e_backend.py)
  dataDir: process.env.E2E_DATA_DIR,
  authStatePath: process.env.E2E_AUTH_STATE_PATH || "e2e/.auth/admin.json",
} as const;

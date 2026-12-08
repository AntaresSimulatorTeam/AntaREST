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

import { expect, type APIRequestContext, type APIResponse } from "@playwright/test";
import { E2E_ENV } from "../env";

export interface StudyMetadata {
  id: string;
  name: string;
  version: string;
  workspace: string;
  managed: boolean;
  folder: string | null;
}

/** Thin JWT-authenticated client over the AntaREST API, for test setup and backend assertions. */
export class ApiClient {
  private constructor(
    private readonly request: APIRequestContext,
    private readonly token: string,
  ) {}

  static async authenticate(request: APIRequestContext, username: string, password: string) {
    const res = await request.post(`${E2E_ENV.apiUrl}/v1/login`, { data: { username, password } });
    const { access_token: token } = await ApiClient.json<{ access_token: string }>(res);
    return new ApiClient(request, token);
  }

  private static async json<T>(res: APIResponse): Promise<T> {
    expect(res.ok(), `${res.url()} -> ${res.status()} ${await res.text()}`).toBe(true);
    return res.json();
  }

  private get headers() {
    return { Authorization: `Bearer ${this.token}` };
  }

  async scanWorkspace(path: string) {
    await ApiClient.json(
      await this.request.post(`${E2E_ENV.apiUrl}/v1/watcher/_scan`, {
        headers: this.headers,
        params: { path },
      }),
    );
  }

  async listStudies() {
    return ApiClient.json<Record<string, StudyMetadata>>(
      await this.request.get(`${E2E_ENV.apiUrl}/v1/studies`, { headers: this.headers }),
    );
  }

  async waitForStudyByName(name: string, timeoutMs = 30_000) {
    let study: StudyMetadata | undefined;
    await expect
      .poll(
        async () => {
          study = Object.values(await this.listStudies()).find((s) => s.name === name);
          return study;
        },
        { message: `study "${name}" listed by the API`, timeout: timeoutMs },
      )
      .toBeDefined();
    return study as StudyMetadata;
  }

  async createStudy(name: string, version?: string) {
    return ApiClient.json<string>(
      await this.request.post(`${E2E_ENV.apiUrl}/v1/studies`, {
        headers: this.headers,
        params: version ? { name, version } : { name },
      }),
    );
  }

  async deleteStudy(studyId: string) {
    await ApiClient.json(
      await this.request.delete(`${E2E_ENV.apiUrl}/v1/studies/${studyId}`, {
        headers: this.headers,
        params: { children: true },
      }),
    );
  }
}

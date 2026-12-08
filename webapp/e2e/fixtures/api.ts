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

// Response shapes mirror the backend DTOs, trimmed to the fields specs use.

export interface StudyMetadata {
  id: string;
  name: string;
  version: string;
  type: "rawstudy" | "variantstudy";
  workspace: string;
  managed: boolean;
  archived: boolean;
  folder: string | null;
  directory_id: string | null;
  parent_id: string | null;
}

export interface VariantTree {
  node: StudyMetadata;
  children: VariantTree[];
}

export interface Command {
  id: string;
  action: string;
  args: unknown;
}

export interface Directory {
  id: string;
  name: string;
  parentId: string | null;
}

export interface FavoriteStudy {
  studyId: string;
  studyName: string;
}

export interface FavoriteDirectory {
  directoryId: string;
  directoryName: string;
}

/** Backend `TaskStatus`: 1 pending, 2 running, 3 completed, 4 failed, 5 timeout, 6 cancelled. */
export interface Task {
  id: string;
  name: string;
  status: number;
  type: string | null;
  refId: string | null;
}

export interface FileDownload {
  id: string;
  name: string;
  filename: string;
  ready: boolean;
  failed: boolean;
}

export const RoleType = { READER: 10, RUNNER: 20, WRITER: 30, ADMIN: 40 } as const;
export type RoleType = (typeof RoleType)[keyof typeof RoleType];

export interface User {
  id: number;
  name: string;
}

export interface Group {
  id: string;
  name: string;
  /** Only present when listed with `details`. */
  users?: Array<User & { role: RoleType }>;
}

export interface Bot extends User {
  owner: number;
  is_author: boolean;
}

export interface Dataset {
  id: string;
  name: string;
  matrices: Array<{ id: string; name: string }>;
  owner: User;
  groups: Group[];
  public: boolean;
}

type Params = Record<string, string | number | boolean>;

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
    const body = await res.text();
    expect(res.ok(), `${res.url()} -> ${res.status()} ${body}`).toBe(true);
    // 204 responses have an empty body
    return (body ? JSON.parse(body) : undefined) as T;
  }

  private fetch(
    method: "get" | "post" | "put" | "delete",
    path: string,
    params?: Params,
    data?: unknown,
  ) {
    return this.request.fetch(`${E2E_ENV.apiUrl}/v1${path}`, {
      method,
      headers: { Authorization: `Bearer ${this.token}`, "Content-Type": "application/json" },
      params,
      // Playwright sends string data raw, so encode everything (plain strings included) as JSON
      data: data === undefined ? undefined : JSON.stringify(data),
    });
  }

  private async send<T = void>(
    method: "get" | "post" | "put" | "delete",
    path: string,
    params?: Params,
    data?: unknown,
  ) {
    return ApiClient.json<T>(await this.fetch(method, path, params, data));
  }

  // Studies

  async scanWorkspace(path: string) {
    await this.send("post", "/watcher/_scan", { path });
  }

  listStudies() {
    return this.send<Record<string, StudyMetadata>>("get", "/studies");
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

  createStudy(name: string, version?: string) {
    return this.send<string>("post", "/studies", version ? { name, version } : { name });
  }

  getStudy(studyId: string) {
    return this.send<StudyMetadata>("get", `/studies/${studyId}`);
  }

  async studyExists(studyId: string) {
    const res = await this.fetch("get", `/studies/${studyId}`);
    if (res.status() === 404) {
      return false;
    }
    await ApiClient.json(res);
    return true;
  }

  async deleteStudy(studyId: string) {
    await this.send("delete", `/studies/${studyId}`, { children: true });
  }

  getStudyComments(studyId: string) {
    return this.send<string>("get", `/studies/${studyId}/comments`);
  }

  listVariants(studyId: string) {
    return this.send<VariantTree>("get", `/studies/${studyId}/variants`);
  }

  listCommands(studyId: string) {
    return this.send<Command[]>("get", `/studies/${studyId}/commands`);
  }

  // Directories

  listDirectories() {
    return this.send<Directory[]>("get", "/directories");
  }

  createDirectory(name: string, parentId: string | null = null) {
    return this.send<Directory>("post", "/directories", undefined, { name, parentId });
  }

  // The backend refuses to delete a directory tree that still contains studies
  async deleteDirectory(directoryId: string) {
    await this.send("delete", `/directories/${directoryId}`);
  }

  // Favorites

  listFavoriteStudies() {
    return this.send<FavoriteStudy[]>("get", "/favorites/studies");
  }

  async unfavoriteStudy(studyId: string) {
    await this.send("delete", `/favorites/studies/${studyId}`);
  }

  listFavoriteDirectories() {
    return this.send<FavoriteDirectory[]>("get", "/favorites/directories");
  }

  async unfavoriteDirectory(directoryId: string) {
    await this.send("delete", `/favorites/directories/${directoryId}`);
  }

  // Tasks & downloads

  listTasks() {
    return this.send<Task[]>("get", "/tasks");
  }

  listDownloads() {
    return this.send<FileDownload[]>("get", "/downloads");
  }

  // Matrix datasets

  searchDatasets(name = "") {
    return this.send<Dataset[]>("get", "/matrixdataset/_search", { name });
  }

  async deleteDataset(datasetId: string) {
    await this.send("delete", `/matrixdataset/${datasetId}`);
  }

  // Users, groups, roles, bots

  listUsers() {
    return this.send<User[]>("get", "/users");
  }

  createUser(name: string, password: string) {
    return this.send<User>("post", "/users", undefined, { name, password });
  }

  async deleteUser(userId: number) {
    await this.send("delete", `/users/${userId}`);
  }

  listGroups(details = false) {
    return this.send<Group[]>("get", "/groups", { details });
  }

  createGroup(name: string) {
    return this.send<Group>("post", "/groups", undefined, { name });
  }

  async deleteGroup(groupId: string) {
    await this.send("delete", `/groups/${groupId}`);
  }

  async createRole(groupId: string, userId: number, roleType: RoleType) {
    await this.send("post", "/roles", undefined, {
      group_id: groupId,
      identity_id: userId,
      type: roleType,
    });
  }

  listBots() {
    return this.send<Bot[]>("get", "/bots");
  }

  async deleteBot(botId: number) {
    await this.send("delete", `/bots/${botId}`);
  }

  // Maintenance (global state: only use from `*.serial.spec.ts`)

  getMaintenanceMode() {
    return this.send<boolean>("get", "/core/maintenance");
  }

  async setMaintenanceMode(enabled: boolean) {
    await this.send("post", "/core/maintenance", { maintenance: enabled });
  }

  getMaintenanceMessage() {
    return this.send<string>("get", "/core/maintenance/message");
  }

  async setMaintenanceMessage(message: string) {
    await this.send("post", "/core/maintenance/message", undefined, message);
  }
}

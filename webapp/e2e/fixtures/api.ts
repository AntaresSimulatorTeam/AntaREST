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

export interface UserRole {
  group_id: string | null;
  group_name: string;
  identity_id: number;
  type: RoleType;
}

export interface User {
  id: number;
  name: string;
  /** Only present when listed with `details`. */
  roles?: UserRole[];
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

export interface Area {
  id: string;
  name: string;
}

/** `GET /areas?ui=true` entry (not the `PUT /areas/{id}/ui` payload shape). */
export interface AreaUi {
  ui: { x: number; y: number; color_r: number; color_g: number; color_b: number; layers: string };
  layerX: Record<string, number>;
  layerY: Record<string, number>;
  layerColor: Record<string, string>;
}

export interface LinkDto {
  area1: string;
  area2: string;
}

export interface Layer {
  id: string;
  name: string;
  areas: string[];
}

export interface District {
  id: string;
  name: string;
  areas: string[];
  output: boolean;
  comments: string;
}

/** Thermal, renewable and short-term storage list entries. */
export interface Asset {
  id: string;
  name: string;
}

export interface BindingConstraint {
  id: string;
  name: string;
}

export type ConfigFormSection =
  | "general"
  | "optimization"
  | "advancedparameters"
  | "compatibility"
  | "adequacypatch"
  | "thematictrimming"
  | "playlist";

export interface TableModeDto {
  table_id: string;
  table_name: string;
  table_type: string;
  table_columns: string[];
}

export interface XpansionCandidate {
  name: string;
  link: string;
}

export interface Output {
  id: string;
  name: string;
  archived: boolean;
}

export type JobStatus = "pending" | "running" | "success" | "failed";
export type LogType = "STDOUT" | "STDERR";

export interface Job {
  id: string;
  study_id: string;
  launcher: string | null;
  status: JobStatus;
  creation_date: string;
  completion_date: string | null;
  msg: string | null;
  output_id: string | null;
  exit_code: number | null;
  owner: User | null;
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

  // Areas & topology

  listAreas(studyId: string) {
    return this.send<Area[]>("get", `/studies/${studyId}/areas`);
  }

  listAreasUi(studyId: string) {
    return this.send<Record<string, AreaUi>>("get", `/studies/${studyId}/areas`, { ui: true });
  }

  createArea(studyId: string, name: string) {
    return this.send<Area>("post", `/studies/${studyId}/areas`, undefined, { name, type: "AREA" });
  }

  getAreaProperties(studyId: string, areaId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/areas/${areaId}/properties/form`,
    );
  }

  listLinks(studyId: string) {
    return this.send<LinkDto[]>("get", `/studies/${studyId}/links`);
  }

  createLink(studyId: string, area1: string, area2: string) {
    return this.send<LinkDto>("post", `/studies/${studyId}/links`, undefined, { area1, area2 });
  }

  listLayers(studyId: string) {
    return this.send<Layer[]>("get", `/studies/${studyId}/layers`);
  }

  listDistricts(studyId: string) {
    return this.send<District[]>("get", `/studies/${studyId}/districts`);
  }

  // Assets

  listThermalClusters(studyId: string, areaId: string) {
    return this.send<Asset[]>("get", `/studies/${studyId}/areas/${areaId}/clusters/thermal`);
  }

  listRenewableClusters(studyId: string, areaId: string) {
    return this.send<Asset[]>("get", `/studies/${studyId}/areas/${areaId}/clusters/renewable`);
  }

  listStorages(studyId: string, areaId: string) {
    return this.send<Asset[]>("get", `/studies/${studyId}/areas/${areaId}/storages`);
  }

  // Hydro & binding constraints

  getHydroForm(studyId: string, areaId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/areas/${areaId}/hydro/form`,
    );
  }

  getHydroInflowStructure(studyId: string, areaId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/areas/${areaId}/hydro/inflow-structure`,
    );
  }

  getHydroAllocation(studyId: string, areaId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/areas/${areaId}/hydro/allocation/form`,
    );
  }

  getHydroCorrelation(studyId: string, areaId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/areas/${areaId}/hydro/correlation/form`,
    );
  }

  listBindingConstraints(studyId: string) {
    return this.send<BindingConstraint[]>("get", `/studies/${studyId}/bindingconstraints`);
  }

  // Study configuration

  getConfigForm<T = Record<string, unknown>>(studyId: string, section: ConfigFormSection) {
    return this.send<T>("get", `/studies/${studyId}/config/${section}/form`);
  }

  // `renewableGenerationModelling` lives here
  async updateAdvancedParameters(studyId: string, body: Record<string, unknown>) {
    await this.send("put", `/studies/${studyId}/config/advancedparameters/form`, undefined, body);
  }

  // `hydroPmax` lives here
  async updateCompatibilityParameters(studyId: string, body: Record<string, unknown>) {
    await this.send("put", `/studies/${studyId}/config/compatibility/form`, undefined, body);
  }

  // Table modes

  listTableModes() {
    return this.send<TableModeDto[]>("get", "/tablemode");
  }

  async deleteTableMode(tableId: string) {
    await this.send("delete", `/tablemode/${tableId}`);
  }

  // Xpansion

  getXpansionSettings(studyId: string) {
    return this.send<Record<string, unknown>>(
      "get",
      `/studies/${studyId}/extensions/xpansion/settings`,
    );
  }

  async xpansionExists(studyId: string) {
    const res = await this.fetch("get", `/studies/${studyId}/extensions/xpansion/settings`);
    if (res.status() === 404) {
      return false;
    }
    await ApiClient.json(res);
    return true;
  }

  listXpansionCandidates(studyId: string) {
    return this.send<XpansionCandidate[]>(
      "get",
      `/studies/${studyId}/extensions/xpansion/candidates`,
    );
  }

  async deleteXpansion(studyId: string) {
    await this.send("delete", `/studies/${studyId}/extensions/xpansion`);
  }

  // Outputs, copy & raw files

  listOutputs(studyId: string) {
    return this.send<Output[]>("get", `/studies/${studyId}/outputs`);
  }

  // Synchronous copy (`use_task: false`): returns the new study ID, not a task ID
  copyStudy(studyId: string, studyName: string, withOutputs = true) {
    return this.send<string>("post", `/studies/${studyId}/copy`, {
      study_name: studyName,
      with_outputs: withOutputs,
      use_task: false,
    });
  }

  getRaw<T = unknown>(studyId: string, path: string, depth = 1) {
    return this.send<T>("get", `/studies/${studyId}/raw`, { path, depth });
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

  // Launcher jobs

  listJobs(studyId?: string) {
    return this.send<Job[]>("get", "/launcher/jobs", studyId ? { study: studyId } : undefined);
  }

  getJob(jobId: string) {
    return this.send<Job>("get", `/launcher/jobs/${jobId}`);
  }

  getJobLog(jobId: string, logType: LogType = "STDOUT") {
    return this.send<string | null>("get", `/launcher/jobs/${jobId}/logs`, { log_type: logType });
  }

  killJob(jobId: string) {
    return this.send<Job>("post", `/launcher/jobs/${jobId}/kill`);
  }

  // Matrix datasets

  searchDatasets(name = "") {
    return this.send<Dataset[]>("get", "/matrixdataset/_search", { name });
  }

  async deleteDataset(datasetId: string) {
    await this.send("delete", `/matrixdataset/${datasetId}`);
  }

  // Users, groups, roles, bots

  listUsers(details = false) {
    return this.send<User[]>("get", "/users", { details });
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

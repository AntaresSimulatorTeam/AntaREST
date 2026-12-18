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

import type { GetUserResourceContentParams } from "@/services/api/studies/userResources/types";
import type { Study } from "@/services/api/studies/types";
import { studyKeys } from "../studies/keys";

export const userResourceKeys = {
  all: () => [...studyKeys.all(), "userResources"] as const,
  study: (studyId: Study["id"]) => [...userResourceKeys.all(), { studyId }] as const,
  fileTree: (studyId: Study["id"]) => [...userResourceKeys.study(studyId), "fileTree"] as const,
  fileContent: ({ studyId, path }: GetUserResourceContentParams) =>
    [...userResourceKeys.study(studyId), "fileContent", path] as const,
  createFolder: (studyId: Study["id"]) =>
    [...userResourceKeys.study(studyId), "createUserResourceFolder"] as const,
  createOrReplaceFile: (studyId: Study["id"]) =>
    [...userResourceKeys.study(studyId), "createOrReplaceUserResourceFile"] as const,
  delete: (studyId: Study["id"]) =>
    [...userResourceKeys.study(studyId), "deleteUserResource"] as const,
};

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

import {
  createOrReplaceUserResource,
  deleteUserResource,
} from "@/services/api/studies/userResources";
import type {
  CreateOrReplaceUserResourceParams,
  DeleteUserResourceParams,
  UserResourcesParams,
} from "@/services/api/studies/userResources/types";
import { mutationOptions } from "@tanstack/react-query";
import { userResourceKeys } from "./keys";

type CreateOrReplaceParams<T extends CreateOrReplaceUserResourceParams["resourceType"]> = Omit<
  Extract<CreateOrReplaceUserResourceParams, { resourceType: T }>,
  "studyId" | "resourceType"
>;

export const userResourceMutations = {
  createFolder: (studyId: UserResourcesParams["studyId"]) => {
    return mutationOptions({
      mutationKey: userResourceKeys.createFolder(studyId),
      mutationFn: (params: CreateOrReplaceParams<"folder">) => {
        return createOrReplaceUserResource({ ...params, studyId, resourceType: "folder" });
      },
    });
  },
  createOrReplaceFile: (studyId: UserResourcesParams["studyId"]) => {
    return mutationOptions({
      mutationKey: userResourceKeys.createOrReplaceFile(studyId),
      mutationFn: (params: CreateOrReplaceParams<"file">) => {
        return createOrReplaceUserResource({ ...params, studyId, resourceType: "file" });
      },
    });
  },
  delete: (studyId: UserResourcesParams["studyId"]) => {
    return mutationOptions({
      mutationKey: userResourceKeys.delete(studyId),
      mutationFn: (params: Omit<DeleteUserResourceParams, "studyId">) => {
        return deleteUserResource({ ...params, studyId });
      },
    });
  },
};

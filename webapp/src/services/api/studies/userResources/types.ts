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

import type z from "zod";
import type { Study } from "../types";
import type { userResourceTypeSchema } from "./schemas";

type UserResourceType = z.infer<typeof userResourceTypeSchema>;

export interface UserResourcesParams {
  studyId: Study["id"];
}

export interface GetUserResourceTreeParams extends UserResourcesParams {
  signal?: AbortSignal;
}

export interface GetUserResourceContentParams extends UserResourcesParams {
  path: string;
  signal?: AbortSignal;
}

export interface DeleteUserResourceParams extends UserResourcesParams {
  path: string;
}

interface CreateOrReplaceUserResourceBaseParams<T extends UserResourceType>
  extends UserResourcesParams {
  path: string;
  resourceType: T;
}

export type CreateOrReplaceUserResourceParams =
  | (CreateOrReplaceUserResourceBaseParams<"file"> & {
      file: File;
    })
  | (CreateOrReplaceUserResourceBaseParams<"folder"> & {
      file?: never;
    });

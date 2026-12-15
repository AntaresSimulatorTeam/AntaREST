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

import { getUserResourceContent, getUserResourcesTree } from "@/services/api/studies/userResources";
import type { GetUserResourceContentParams } from "@/services/api/studies/userResources/types";
import type { Study } from "@/services/api/studies/types";
import { queryOptions } from "@tanstack/react-query";
import { userResourceKeys } from "./keys";

export const userResourceQueries = {
  fileTree: (studyId: Study["id"]) =>
    queryOptions({
      queryKey: userResourceKeys.fileTree(studyId),
      queryFn: ({ signal }) => getUserResourcesTree({ studyId, signal }),
    }),
  fileContent: (resource: GetUserResourceContentParams) =>
    queryOptions({
      queryKey: userResourceKeys.fileContent(resource),
      queryFn: ({ signal }) => getUserResourceContent({ ...resource, signal }),
      // No background refetch while the file is displayed: it would replace the content
      // under the editor and discard unsaved changes. Mutations invalidate it explicitly.
      staleTime: Infinity,
      // Drop the content once the file is closed, so reopening it reads the latest version.
      gcTime: 0,
    }),
};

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

import { invalidateQueriesAfterMutation } from "@/queries/invalidateQueriesAfterMutation";
import { userResourceKeys } from "@/queries/userResources/keys";
import { userResourceMutations } from "@/queries/userResources/mutations";
import type { UserResourcesParams } from "@/services/api/studies/userResources/types";
import { useMutation, useQueryClient } from "@tanstack/react-query";

function useCreateOrReplaceUserResourceFile({ studyId }: UserResourcesParams) {
  const queryClient = useQueryClient();

  return useMutation({
    ...userResourceMutations.createOrReplaceFile(studyId),
    onSuccess: (_, { path }) => {
      return Promise.all([
        // The file may be new
        invalidateQueriesAfterMutation(queryClient, userResourceKeys.fileTree(studyId)),
        invalidateQueriesAfterMutation(
          queryClient,
          userResourceKeys.fileContent({ studyId, path }),
        ),
      ]);
    },
  });
}

export default useCreateOrReplaceUserResourceFile;

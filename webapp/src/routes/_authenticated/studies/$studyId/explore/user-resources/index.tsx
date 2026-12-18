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

import FileExplorer from "@/components/FileExplorer";
import { userResourceQueries } from "@/queries/userResources/queries";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute, linkOptions } from "@tanstack/react-router";
import useStudy from "../../-hooks/useStudy";
import UserResourceActions from "./-components/UserResourceActions";
import useCreateOrReplaceUserResourceFile from "./-hooks/useCreateOrReplaceUserResourceFile";
import useDeleteUserResource from "./-hooks/useDeleteUserResource";

export const Route = createFileRoute("/_authenticated/studies/$studyId/explore/user-resources/")({
  validateSearch: (search) => ({
    path: (search.path as string) || undefined,
  }),
  component: UserResources,
});

function UserResources() {
  const study = useStudy();
  const { path } = Route.useSearch();
  const isDatabaseStudy = study.storageMode === "database";
  const createOrReplaceFile = useCreateOrReplaceUserResourceFile({
    studyId: study.id,
  });
  const deleteResource = useDeleteUserResource({ studyId: study.id });
  const treeQuery = useQuery({
    ...userResourceQueries.fileTree(study.id),
    enabled: isDatabaseStudy,
  });

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  if (!isDatabaseStudy) {
    throw new Error(`${Route.path} is only available for studies with database storage mode.`);
  }

  return (
    <FileExplorer
      splitId="user-resources"
      treeQuery={treeQuery}
      selectedPath={path}
      getItemLinkOptions={(itemPath) =>
        linkOptions({
          to: "/studies/$studyId/explore/user-resources",
          params: { studyId: study.id },
          search: { path: itemPath || undefined },
        })
      }
      getFileContentQueryOptions={(itemPath) =>
        userResourceQueries.fileContent({ studyId: study.id, path: itemPath })
      }
      onSaveFile={(item, file) => createOrReplaceFile.mutateAsync({ path: item.path, file })}
      onDelete={(item) => deleteResource.mutateAsync({ path: item.path })}
      renderActions={(item) => <UserResourceActions studyId={study.id} item={item} />}
    />
  );
}

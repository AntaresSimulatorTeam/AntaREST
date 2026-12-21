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
import { outputQueries } from "@/queries/outputs/queries";
import { useQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import z from "zod";

const searchSchema = z.object({
  path: z.string().min(1).optional().catch(undefined),
});

export const Route = createFileRoute(
  "/_authenticated/studies/$studyId/explore/outputs/$outputId/files/",
)({
  validateSearch: searchSchema,
  component: OutputFiles,
});

function OutputFiles() {
  const params = Route.useParams();
  const { path } = Route.useSearch();
  const treeQuery = useQuery(outputQueries.fileTree(params));

  ////////////////////////////////////////////////////////////////
  // JSX
  ////////////////////////////////////////////////////////////////

  return (
    <FileExplorer
      splitId="output-files"
      treeQuery={treeQuery}
      selectedPath={path}
      getItemLinkOptions={(itemPath) => ({
        to: "/studies/$studyId/explore/outputs/$outputId/files",
        params,
        // Keep the results selection, to restore it when going back to results
        search: (prev) => ({ ...prev, path: itemPath || undefined }),
      })}
      getFileContentQueryOptions={(itemPath) =>
        outputQueries.fileContent({ ...params, path: itemPath })
      }
    />
  );
}

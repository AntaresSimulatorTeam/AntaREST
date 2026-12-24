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

import { getOutputs } from "@/services/api/studies/outputs";
import { getGemsViewMatrix, getGemsViews } from "@/services/api/studies/outputs/gemsViews";
import type { GemsViewMatrixParams } from "@/services/api/studies/outputs/gemsViews/types";
import { getOutputFileContent, getOutputFilesTree } from "@/services/api/studies/outputs/rawFiles";
import type { OutputFileParams } from "@/services/api/studies/outputs/rawFiles/types";
import type { OutputParams } from "@/services/api/studies/outputs/types";
import type { Study } from "@/services/api/studies/types";
import { queryOptions } from "@tanstack/react-query";
import { DEFAULT_STALE_TIME_MS } from "../queryClient";
import { queryListOptions } from "../utils";
import { outputKeys } from "./keys";

export const outputQueries = {
  list: (studyId: Study["id"]) => {
    return queryListOptions({
      queryKey: outputKeys.list(studyId),
      queryFn: () => getOutputs({ studyId }),
    });
  },
  gemsViews: (output: OutputParams) =>
    queryOptions({
      queryKey: outputKeys.gemsViews(output),
      queryFn: ({ signal }) => getGemsViews(output, signal),
      staleTime: ({ state }) => (state.data?.status === "READY" ? DEFAULT_STALE_TIME_MS : 0),
    }),
  gemsViewMatrix: (params: GemsViewMatrixParams) =>
    queryOptions({
      queryKey: outputKeys.gemsViewMatrix(params),
      queryFn: ({ signal }) => getGemsViewMatrix(params, signal),
      // Even a 500 can mean an invalid GEMS file. Show the error immediately and let the user retry.
      retry: false,
    }),
  fileTree: (output: OutputParams) =>
    queryOptions({
      queryKey: outputKeys.fileTree(output),
      queryFn: ({ signal }) => getOutputFilesTree(output, signal),
      // The file tree of an output never changes
      staleTime: "static",
    }),
  fileContent: (file: OutputFileParams) =>
    queryOptions({
      queryKey: outputKeys.fileContent(file),
      queryFn: ({ signal }) => getOutputFileContent(file, signal),
      // Keep the original bytes for as long as the file is open
      // Not "static": output files should not change, but they still can through the Debug
      // view (filesystem studies), and "static" would ignore the invalidation.
      staleTime: Infinity,
      gcTime: 0,
    }),
};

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

import { userResourceKeys } from "@/queries/userResources/keys";
import {
  createOrReplaceUserResource,
  deleteUserResource,
} from "@/services/api/studies/userResources";
import type { UserResourcesParams } from "@/services/api/studies/userResources/types";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { act, renderHook } from "@testing-library/react";
import useCreateOrReplaceUserResourceFile from "../useCreateOrReplaceUserResourceFile";
import useCreateUserResourceFolder from "../useCreateUserResourceFolder";
import useDeleteUserResource from "../useDeleteUserResource";

vi.mock("@/services/api/studies/userResources");

const studyId = "study";
const treeKey = userResourceKeys.fileTree(studyId);
const contentKey = userResourceKeys.fileContent({ studyId, path: "docs/a.txt" });

function setup<T>(useHook: (params: UserResourcesParams) => T) {
  const client = createQueryClient();
  client.setQueryData(treeKey, { files: [], directories: [] });
  client.setQueryData(contentKey, new Blob(["a"]));
  const { result } = renderHook(() => useHook({ studyId }), {
    wrapper: createQueryWrapper(client),
  });

  return { client, result };
}

describe("User Resources mutations", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(createOrReplaceUserResource).mockResolvedValue(undefined);
    vi.mocked(deleteUserResource).mockResolvedValue(undefined);
  });

  describe("useCreateUserResourceFolder", () => {
    test("should create the folder and invalidate the tree", async () => {
      const { client, result } = setup(useCreateUserResourceFolder);

      await act(() => result.current.mutateAsync({ path: "docs/new" }));

      expect(createOrReplaceUserResource).toHaveBeenCalledWith({
        studyId,
        path: "docs/new",
        resourceType: "folder",
      });
      expect(client.getQueryState(treeKey)?.isInvalidated).toBe(true);
      expect(client.getQueryState(contentKey)?.isInvalidated).toBe(false);
    });
  });

  describe("useCreateOrReplaceUserResourceFile", () => {
    test("should save the file and invalidate the tree and the file content", async () => {
      const { client, result } = setup(useCreateOrReplaceUserResourceFile);
      const file = new File(["b"], "a.txt");

      await act(() => result.current.mutateAsync({ path: "docs/a.txt", file }));

      expect(createOrReplaceUserResource).toHaveBeenCalledWith({
        studyId,
        path: "docs/a.txt",
        resourceType: "file",
        file,
      });
      expect(client.getQueryState(treeKey)?.isInvalidated).toBe(true);
      expect(client.getQueryState(contentKey)?.isInvalidated).toBe(true);
    });
  });

  describe("useDeleteUserResource", () => {
    test("should delete the resource, invalidate the tree and remove the file content", async () => {
      const { client, result } = setup(useDeleteUserResource);

      await act(() => result.current.mutateAsync({ path: "docs/a.txt" }));

      expect(deleteUserResource).toHaveBeenCalledWith({ studyId, path: "docs/a.txt" });
      expect(client.getQueryState(treeKey)?.isInvalidated).toBe(true);
      expect(client.getQueryState(contentKey)).toBeUndefined();
    });

    test("should not invalidate the tree when the deletion fails", async () => {
      vi.mocked(deleteUserResource).mockRejectedValue(new Error("Forbidden"));
      const { client, result } = setup(useDeleteUserResource);

      await act(() =>
        expect(result.current.mutateAsync({ path: "docs/a.txt" })).rejects.toThrow("Forbidden"),
      );

      expect(client.getQueryState(treeKey)?.isInvalidated).toBe(false);
    });
  });
});

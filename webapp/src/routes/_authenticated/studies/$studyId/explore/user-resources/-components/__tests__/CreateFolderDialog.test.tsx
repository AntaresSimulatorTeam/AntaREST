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

import type { FolderTree } from "@/services/api/files/types";
import { createOrReplaceUserResource } from "@/services/api/studies/userResources";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import DialogProvider from "@/components/dialogs/DialogProvider";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import CreateFolderDialog from "../CreateFolderDialog";

vi.mock("@/services/api/studies/userResources");

const currentFolder: FolderTree = {
  name: "docs",
  files: ["notes.txt"],
  directories: [
    { name: "reports", files: [], directories: [{ name: "2026", files: [], directories: [] }] },
  ],
};

function renderDialog() {
  const root = createRootRoute({
    component: () => (
      <DialogProvider>
        <CreateFolderDialog
          open
          onCancel={vi.fn()}
          studyId="study"
          currentPath="docs"
          currentFolder={currentFolder}
        />
      </DialogProvider>
    ),
  });
  const router = createRouter({
    routeTree: root,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });

  render(<RouterProvider router={router} />, {
    wrapper: createQueryWrapper(createQueryClient()),
  });

  return userEvent.setup();
}

async function submitFolder(user: ReturnType<typeof userEvent.setup>, folder: string) {
  await user.type(await screen.findByRole("textbox"), folder);
  await user.click(screen.getByRole("button", { name: "global.create" }));
}

describe("CreateFolderDialog", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("validation", () => {
    test.each(["reports", "reports/2026", "reports/2026/"])(
      "should reject the existing folder '%s'",
      async (folder) => {
        const user = renderDialog();

        await submitFolder(user, folder);

        expect(
          await screen.findByText("study.fileExplorer.folder.new.error.folderExists"),
        ).toBeVisible();
        expect(createOrReplaceUserResource).not.toHaveBeenCalled();
      },
    );

    test.each(["notes.txt", "notes.txt/sub"])(
      "should reject the path '%s' that goes through a file",
      async (folder) => {
        const user = renderDialog();

        await submitFolder(user, folder);

        expect(
          await screen.findByText("study.fileExplorer.folder.new.error.fileExists"),
        ).toBeVisible();
        expect(createOrReplaceUserResource).not.toHaveBeenCalled();
      },
    );
    test.each(["./reports", "reports/.", "reports/../notes"])(
      "should reject the path '%s' with dot segments",
      async (folder) => {
        const user = renderDialog();

        await submitFolder(user, folder);

        expect(await screen.findByText("form.field.path.invalid")).toBeVisible();
        expect(createOrReplaceUserResource).not.toHaveBeenCalled();
      },
    );
  });

  describe("creation", () => {
    test("should create a new folder relative to the current folder", async () => {
      vi.mocked(createOrReplaceUserResource).mockResolvedValue();
      const user = renderDialog();

      await submitFolder(user, "reports/2027");

      await vi.waitFor(() =>
        expect(createOrReplaceUserResource).toHaveBeenCalledWith({
          studyId: "study",
          path: "docs/reports/2027",
          resourceType: "folder",
        }),
      );
    });
  });
});

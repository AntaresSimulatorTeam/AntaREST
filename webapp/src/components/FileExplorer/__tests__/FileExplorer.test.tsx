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

import type { FilesTree } from "@/services/api/files/types";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { queryOptions, useQuery } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useImperativeHandle } from "react";
import DialogProvider from "@/components/dialogs/DialogProvider";
import FileExplorer, { type FileExplorerProps } from "..";

vi.mock("@/components/JSONEditor", () => ({
  default: function JSONEditorMock({
    json,
    onSave,
    onSaveSuccessful,
    onStateChange,
    apiRef,
  }: {
    json: unknown;
    onSave?: (json: unknown) => Promise<unknown>;
    onSaveSuccessful?: (json: unknown) => void;
    onStateChange?: (state: { isDirty: boolean; isSaving: boolean }) => void;
    apiRef?: React.Ref<{ save: VoidFunction }>;
  }) {
    useImperativeHandle(apiRef, () => ({
      save: () => onSave?.(json).then(() => onSaveSuccessful?.(json)),
    }));

    return (
      <button onClick={() => onStateChange?.({ isDirty: true, isSaving: false })}>
        {JSON.stringify(json)}
      </button>
    );
  },
}));

const tree: FilesTree = {
  files: ["config.json"],
  directories: [{ name: "docs", files: ["readme.txt"], directories: [] }],
};

let jsonContent = '{"a":1}';

const getFileContent = vi.fn((path: string) => {
  const content = path === "config.json" ? jsonContent : "Hello";
  // jsdom's Blob does not implement `text()`
  return Promise.resolve(
    Object.assign(new Blob([content]), { text: () => Promise.resolve(content) }),
  );
});

type EditionProps = Pick<FileExplorerProps, "onSaveFile" | "onDelete" | "renderActions">;

function renderExplorer(href: string, props: EditionProps = {}) {
  const root = createRootRoute({
    component: () => (
      <DialogProvider>
        <Outlet />
      </DialogProvider>
    ),
  });
  const explorer = createRoute({
    getParentRoute: () => root,
    path: "/",
    validateSearch: (search): { path?: string } => ({
      path: typeof search.path === "string" ? search.path : undefined,
    }),
    component: function Explorer() {
      const { path } = explorer.useSearch();
      const treeQuery = useQuery({ queryKey: ["tree"], queryFn: () => tree });

      return (
        <FileExplorer
          splitId="test"
          treeQuery={treeQuery}
          selectedPath={path}
          getItemLinkOptions={(itemPath) => ({ to: "/", search: { path: itemPath || undefined } })}
          getFileContentQueryOptions={(itemPath) =>
            queryOptions({
              queryKey: ["content", itemPath] as const,
              queryFn: () => getFileContent(itemPath),
            })
          }
          {...props}
        />
      );
    },
  });
  const router = createRouter({
    routeTree: root.addChildren([explorer]),
    history: createMemoryHistory({ initialEntries: [href] }),
  });

  const queryClient = createQueryClient();

  render(<RouterProvider router={router} />, {
    wrapper: createQueryWrapper(queryClient),
  });

  return { router, queryClient, user: userEvent.setup() };
}

describe("FileExplorer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    jsonContent = '{"a":1}';
  });

  describe("navigation", () => {
    test("should navigate to a folder item from the folder view", async () => {
      const { router, user } = renderExplorer("/");

      // The root folder lists its items next to the tree: click the one of the list
      const docsItems = await screen.findAllByText("docs");
      await user.click(docsItems[1]);

      expect(await screen.findByText("readme.txt")).toBeVisible();
      expect(router.state.location.search).toEqual({ path: "docs" });
    });
  });

  describe("read-only mode", () => {
    test("should not allow edition without handlers", async () => {
      renderExplorer("/?path=docs");

      expect(await screen.findByText("readme.txt")).toBeVisible();
      expect(screen.queryByRole("button", { name: "global.delete" })).not.toBeInTheDocument();
    });

    test("should display a text file without editor", async () => {
      renderExplorer("/?path=docs%2Freadme.txt");

      expect(await screen.findByText("Hello")).toBeVisible();
      expect(screen.queryByRole("textbox", { name: "readme.txt" })).not.toBeInTheDocument();
      expect(screen.queryByRole("button", { name: "global.save" })).not.toBeInTheDocument();
    });
  });

  describe("edition", () => {
    test("should render the actions of the selected item", async () => {
      const renderActions = vi.fn(() => <button>Upload</button>);
      renderExplorer("/?path=docs%2Freadme.txt", { renderActions });

      expect(await screen.findByText("Hello")).toBeVisible();
      expect(screen.getByRole("button", { name: "Upload" })).toBeVisible();
      expect(renderActions).toHaveBeenCalledWith(
        expect.objectContaining({ path: "docs/readme.txt", type: "text" }),
      );
    });

    test("should save an edited JSON file", async () => {
      const onSaveFile = vi.fn(() => Promise.resolve());
      const { user } = renderExplorer("/?path=config.json", { onSaveFile });

      await user.click(await screen.findByRole("button", { name: '{"a":1}' }));
      await user.click(screen.getByRole("button", { name: "global.save" }));

      expect(onSaveFile).toHaveBeenCalledWith(
        expect.objectContaining({ path: "config.json" }),
        expect.any(File),
      );
    });

    test("should reset the unsaved state of a JSON file when its content is replaced", async () => {
      const { queryClient, user } = renderExplorer("/?path=config.json", {
        onSaveFile: () => Promise.resolve(),
      });

      await user.click(await screen.findByRole("button", { name: '{"a":1}' }));

      expect(screen.getByRole("button", { name: "global.save" })).toBeEnabled();

      // E.g. an upload of a new version of the file
      jsonContent = '{"a":2}';
      await queryClient.invalidateQueries({ queryKey: ["content", "config.json"] });

      expect(await screen.findByRole("button", { name: '{"a":2}' })).toBeVisible();
      expect(screen.getByRole("button", { name: "global.save" })).toBeDisabled();
    });

    test("should end the saving state of a JSON file when the save refreshes its content", async () => {
      const { queryClient, user } = renderExplorer("/?path=config.json", {
        onSaveFile: async () => {
          jsonContent = '{"a":2}';
          await queryClient.invalidateQueries({ queryKey: ["content", "config.json"] });
        },
      });

      await user.click(await screen.findByRole("button", { name: '{"a":1}' }));
      await user.click(screen.getByRole("button", { name: "global.save" }));

      expect(await screen.findByRole("button", { name: '{"a":2}' })).toBeVisible();
      await waitFor(() => expect(screen.queryByRole("progressbar")).not.toBeInTheDocument());
      expect(screen.getByRole("button", { name: "global.save" })).toBeDisabled();
    });

    test("should save an edited text file", async () => {
      const onSaveFile = vi.fn<NonNullable<FileExplorerProps["onSaveFile"]>>(() =>
        Promise.resolve(),
      );
      const { user } = renderExplorer("/?path=docs%2Freadme.txt", { onSaveFile });

      const editor = await screen.findByRole("textbox", { name: "readme.txt" });
      const saveButton = screen.getByRole("button", { name: "global.save" });

      expect(editor).toHaveValue("Hello");
      expect(saveButton).toBeDisabled();

      await user.type(editor, " world");
      await user.click(saveButton);

      expect(onSaveFile).toHaveBeenCalledWith(
        expect.objectContaining({ path: "docs/readme.txt" }),
        expect.any(File),
      );

      const [, file] = onSaveFile.mock.calls[0];

      expect(file.name).toBe("readme.txt");
      // jsdom's Blob does not implement `text()`
      const content = await new Promise((resolve) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.readAsText(file);
      });

      expect(content).toBe("Hello world");
    });

    test("should delete a folder item after confirmation", async () => {
      const onDelete = vi.fn(() => Promise.resolve());
      const { user } = renderExplorer("/?path=docs", { onDelete });

      await user.click(await screen.findByRole("button", { name: "global.delete" }));
      await user.click(screen.getByRole("menuitem", { name: "global.delete" }));
      await user.click(await screen.findByRole("button", { name: "global.delete" }));

      expect(onDelete).toHaveBeenCalledWith(expect.objectContaining({ path: "docs/readme.txt" }));
    });
  });
});

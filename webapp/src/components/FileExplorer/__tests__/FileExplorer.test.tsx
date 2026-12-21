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

import DialogProvider from "@/components/dialogs/DialogProvider";
import type { JSONEditorProps } from "@/components/JSONEditor";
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
import FileExplorer, { type FileExplorerProps } from "..";

vi.mock("@/components/JSONEditor", () => ({
  default: function JSONEditorMock({
    json,
    onSave,
    onSaveSuccessful,
    onStateChange,
    apiRef,
  }: Pick<JSONEditorProps, "json" | "onSave" | "onSaveSuccessful" | "onStateChange" | "apiRef">) {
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
  files: ["config.json", "chart.svg", "photo.png"],
  directories: [{ name: "docs", files: ["readme.txt"], directories: [] }],
};

let jsonContent = '{"a":1}';
const svgContent = '<svg xmlns="http://www.w3.org/2000/svg"><circle r="1" /></svg>';
const pngBlob = new Blob(["png"]);

function createTextBlob(content: string) {
  // jsdom's Blob does not implement `text()`
  return Object.assign(new Blob([content]), { text: () => Promise.resolve(content) });
}

function getFileContent(path: string) {
  const contentByPath: Record<string, Blob> = {
    "config.json": createTextBlob(jsonContent),
    "chart.svg": createTextBlob(svgContent),
    "photo.png": pngBlob,
  };

  return Promise.resolve(contentByPath[path] ?? createTextBlob("Hello"));
}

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
    jsonContent = '{"a":1}';
  });

  describe("navigation", () => {
    test("should navigate to a folder item from the folder view", async () => {
      const { router, user } = renderExplorer("/");

      await user.click(await screen.findByRole("link", { name: "docs" }));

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

  describe("images", () => {
    const { createObjectURL, revokeObjectURL } = URL;

    // After all tests, as the rendered images still revoke their URL on unmount
    afterAll(() => {
      Object.assign(URL, { createObjectURL, revokeObjectURL });
    });

    // jsdom does not implement object URLs: keep the Blob given to the image
    function mockObjectURL() {
      const createObjectURLMock = vi.fn((_blob: Blob) => "blob:image");
      Object.assign(URL, { createObjectURL: createObjectURLMock, revokeObjectURL: vi.fn() });
      return createObjectURLMock;
    }

    test("should display SVG files with a data URL, which cannot access the app", async () => {
      renderExplorer("/?path=chart.svg");

      expect(await screen.findByRole("img", { name: "chart.svg" })).toHaveAttribute(
        "src",
        `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svgContent)}`,
      );
    });

    test("should display other images with the Blob read from the server", async () => {
      const createObjectURLMock = mockObjectURL();
      renderExplorer("/?path=photo.png");

      expect(await screen.findByRole("img", { name: "photo.png" })).toBeVisible();
      // The Blob read from the server is used as is
      expect(createObjectURLMock.mock.calls[0][0]).toBe(pngBlob);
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

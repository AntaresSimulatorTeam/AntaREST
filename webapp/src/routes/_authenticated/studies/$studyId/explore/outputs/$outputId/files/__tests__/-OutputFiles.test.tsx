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

import "../../../-shared/__tests__/setup";

import { outputQueries } from "@/queries/outputs/queries";
import { getOutputFileContent, getOutputFilesTree } from "@/services/api/studies/outputs/rawFiles";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { RouterProvider } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  createOutputTestRouter,
  preloadOutputViewer,
} from "../../../-shared/__tests__/createOutputTestRouter";
import { output } from "../../../-shared/__tests__/fixtures";

vi.mock("@/services/api/studies/outputs/gemsViews", () => ({
  getGemsViews: vi.fn().mockResolvedValue({ status: "READY", views: [] }),
}));
vi.mock("@/services/api/studies/outputs/rawFiles");
vi.mock("@/components/JSONEditor", () => ({
  default: ({ json, mode }: { json: unknown; mode?: string }) => (
    <pre data-mode={mode}>{JSON.stringify(json)}</pre>
  ),
}));

const studyId = "study";
const filesPath = `/studies/${studyId}/explore/outputs/${output.id}/files`;
const contentByPath: Record<string, string> = {
  "about.json": '{"name":"Winter"}',
  "logs/solver.log": "Solver started",
};

function openFiles(href = filesPath) {
  const client = createQueryClient();
  client.setQueryData(outputQueries.list(studyId).queryKey, [output]);
  const router = createOutputTestRouter(href);

  render(<RouterProvider router={router} />, { wrapper: createQueryWrapper(client) });

  return { router, user: userEvent.setup() };
}
describe("OutputFiles", () => {
  beforeAll(preloadOutputViewer);

  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(getOutputFilesTree).mockResolvedValue({
      files: ["about.json", "data.bin"],
      directories: [{ name: "logs", files: ["solver.log"], directories: [] }],
    });
    vi.mocked(getOutputFileContent).mockImplementation(({ path }) => {
      const content = contentByPath[path] ?? "";
      // jsdom's Blob does not implement `text()`
      return Promise.resolve(
        Object.assign(new Blob([content]), { text: () => Promise.resolve(content) }),
      );
    });
  });

  describe("browsing", () => {
    test("should list the output files and show the content of the selected file", async () => {
      const { router, user } = openFiles();

      // The root folder lists its items next to the tree
      expect(await screen.findAllByText("about.json")).toHaveLength(2);
      expect(screen.queryByRole("button", { name: "global.delete" })).not.toBeInTheDocument();
      expect(getOutputFilesTree).toHaveBeenCalledWith(
        { studyId, outputId: output.id },
        expect.anything(),
      );

      const [treeItem] = screen.getAllByText("about.json");
      await user.click(treeItem);

      // Output files are read-only
      expect(await screen.findByText('{"name":"Winter"}')).toHaveAttribute("data-mode", "view");
      expect(router.state.location.search).toEqual({ path: "about.json" });
    });

    test("should open a nested file from the URL with its parent folder expanded", async () => {
      openFiles(`${filesPath}?path=logs%2Fsolver.log`);

      expect(await screen.findByText("Solver started")).toBeVisible();
      // Query the tree items by text: jsdom fails to match selectors on ids containing "/"
      const [solverItem] = screen.getAllByText("solver.log");

      expect(screen.getByText("logs").closest("li")).toHaveAttribute("aria-expanded", "true");
      expect(solverItem.closest(".MuiTreeItem-content")).toHaveClass("Mui-selected");
    });
  });

  describe("download", () => {
    test("should not read unsupported files until they are downloaded", async () => {
      // jsdom does not implement object URLs, used by `downloadFile`
      vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
      Object.assign(URL, { createObjectURL: vi.fn(() => "blob:data"), revokeObjectURL: vi.fn() });
      const { user } = openFiles(`${filesPath}?path=data.bin`);

      expect(await screen.findByText("study.fileExplorer.file.unsupported")).toBeVisible();
      expect(getOutputFileContent).not.toHaveBeenCalled();

      await user.click(screen.getByRole("button", { name: "global.export" }));

      expect(getOutputFileContent).toHaveBeenCalledWith(
        { studyId, outputId: output.id, path: "data.bin" },
        expect.anything(),
      );
    });
  });
});

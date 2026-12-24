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
import type { JSONEditorProps } from "@/components/JSONEditor";
import { mockBlob } from "@/tests/mocks/mockBlob";
import { createQueryClient, createQueryWrapper } from "@/tests/queryUtils";
import { downloadFile } from "@/utils/fileUtils";
import { RouterProvider } from "@tanstack/react-router";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import {
  createOutputTestRouter,
  preloadOutputViewer,
} from "../../../-shared/__tests__/createOutputTestRouter";
import { output } from "../../../-shared/__tests__/fixtures";

vi.mock("@/services/api/studies/outputs/rawFiles");
vi.mock("@/utils/fileUtils", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/utils/fileUtils")>()),
  downloadFile: vi.fn(),
}));
vi.mock("@/components/JSONEditor", () => ({
  default: ({ json, mode }: Pick<JSONEditorProps, "json" | "mode">) => (
    <pre data-mode={mode}>{JSON.stringify(json)}</pre>
  ),
}));

const studyId = "study";
const filesPath = `/studies/${studyId}/explore/outputs/${output.id}/files`;
const contentByPath: Record<string, string> = {
  "about.json": '{"name":"Winter"}',
  "logs/solver.log": "Solver started",
};
const dataBlob = new Blob(["binary data"]);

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
    mockBlob();
    vi.mocked(getOutputFilesTree).mockResolvedValue({
      files: ["about.json", "data.bin"],
      directories: [{ name: "logs", files: ["solver.log"], directories: [] }],
    });
    vi.mocked(getOutputFileContent).mockImplementation(({ path }) => {
      if (path === "data.bin") {
        return Promise.resolve(dataBlob);
      }

      return Promise.resolve(new Blob([contentByPath[path] ?? ""]));
    });
  });

  describe("browsing", () => {
    test("should list the output files and show the content of the selected file", async () => {
      // The results selection, kept in the URL to restore it when going back to results
      const resultsSearch = {
        category: "balance",
        view: "view_area",
        location: "area2_node",
        mcYear: 2,
      };
      const { router, user } = openFiles(
        `${filesPath}?category=balance&view=view_area&location=area2_node&mcYear=2`,
      );

      const tree = await screen.findByRole("tree");

      expect(screen.queryByRole("button", { name: "global.delete" })).not.toBeInTheDocument();
      expect(getOutputFilesTree).toHaveBeenCalledWith(
        { studyId, outputId: output.id },
        expect.anything(),
      );

      await user.click(within(tree).getByText("about.json"));

      // Output files are read-only
      expect(await screen.findByText('{"name":"Winter"}')).toHaveAttribute("data-mode", "view");
      expect(router.state.location.search).toEqual({ ...resultsSearch, path: "about.json" });
    });

    test("should open a nested file from the URL with its parent folder expanded", async () => {
      openFiles(`${filesPath}?path=logs%2Fsolver.log`);

      expect(await screen.findByText("Solver started")).toBeVisible();

      const tree = screen.getByRole("tree");
      const treeItem = (name: string) => within(tree).getByText(name).closest('[role="treeitem"]');

      expect(treeItem("logs")).toHaveAttribute("aria-expanded", "true");
      expect(treeItem("solver.log")).toHaveAttribute("aria-checked", "true");
    });
  });

  describe("download", () => {
    test("should not read unsupported files until they are downloaded", async () => {
      const { user } = openFiles(`${filesPath}?path=data.bin`);

      expect(await screen.findByText("study.fileExplorer.file.unsupported")).toBeVisible();
      expect(getOutputFileContent).not.toHaveBeenCalled();

      await user.click(screen.getByRole("button", { name: "global.export" }));

      expect(getOutputFileContent).toHaveBeenCalledWith(
        { studyId, outputId: output.id, path: "data.bin" },
        expect.anything(),
      );
      expect(downloadFile).toHaveBeenCalledTimes(1);

      const [content, fileName] = vi.mocked(downloadFile).mock.calls[0];

      // The downloaded content is the one read from the server
      expect(content).toBe(dataBlob);
      expect(fileName).toBe("data.bin");
    });
  });
});

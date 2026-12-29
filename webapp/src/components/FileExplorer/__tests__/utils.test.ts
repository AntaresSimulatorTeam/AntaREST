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
import {
  getTreeItem,
  getTreeItemInfo,
  getTreeItemType,
  ROOT_FOLDER_NAME,
  ROOT_FOLDER_PATH,
} from "../utils";

const logs = { name: "logs", files: ["solver.log"], directories: [] };
const tree: FilesTree = { files: ["about.json", "chart.png", "data.bin"], directories: [logs] };
describe("FileExplorer utils", () => {
  describe("getTreeItemType()", () => {
    test.each([
      ["about.json", "json"],
      ["solver.log", "text"],
      ["chart.png", "unsupported"],
      ["data.bin", "unsupported"],
    ] as const)("should detect the type of %s as %s", (filename, type) => {
      expect(getTreeItemType(filename)).toBe(type);
    });

    test("should detect folders", () => {
      expect(getTreeItemType(logs)).toBe("folder");
    });
  });

  describe("getTreeItem()", () => {
    test("should find files and folders by their path segments", () => {
      expect(getTreeItem(["logs"], tree)).toBe(logs);
      expect(getTreeItem(["logs", "solver.log"], tree)).toBe("solver.log");
      expect(getTreeItem(["about.json"], tree)).toBe("about.json");
      expect(getTreeItem(["missing", "solver.log"], tree)).toBeUndefined();
      expect(getTreeItem([], tree)).toBeUndefined();
    });
  });

  describe("getTreeItemInfo()", () => {
    test("should get the info of the item at the given path", () => {
      expect(getTreeItemInfo(tree, "logs/solver.log")).toEqual({
        type: "text",
        name: "solver.log",
        path: "logs/solver.log",
        data: "solver.log",
      });
      expect(getTreeItemInfo(tree, "logs")).toEqual({
        type: "folder",
        name: "logs",
        path: "logs",
        data: logs,
      });
    });

    test.each([undefined, "", "missing.txt"])(
      "should fall back to the root folder for %j",
      (path) => {
        expect(getTreeItemInfo(tree, path)).toEqual({
          type: "folder",
          name: ROOT_FOLDER_NAME,
          path: ROOT_FOLDER_PATH,
          data: { ...tree, name: ROOT_FOLDER_NAME },
        });
      },
    );
  });
});

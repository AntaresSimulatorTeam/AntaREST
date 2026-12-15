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

import { uploadFile } from "@/services/api/studies/raw";
import { createOrReplaceUserResource } from "@/services/api/studies/userResources";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import UploadFileButton from "../UploadFileButton";

vi.mock("@/services/api/studies/raw");
vi.mock("@/services/api/studies/userResources");

function selectFile(container: HTMLElement, file: File) {
  const input = container.querySelector("input[type=file]");

  if (!(input instanceof HTMLInputElement)) {
    throw new Error("File input not found");
  }

  return userEvent.setup().upload(input, file);
}

describe("UploadFileButton", () => {
  const file = new File(["content"], "data.txt", { type: "text/plain" });

  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("custom upload", () => {
    test("should upload with the given function instead of the study API", async () => {
      const upload = vi.fn(() => Promise.resolve());
      const onUploadSuccessful = vi.fn();
      const { container } = render(
        <UploadFileButton
          upload={upload}
          path={(f) => `folder/${f.name}`}
          onUploadSuccessful={onUploadSuccessful}
        />,
      );

      await selectFile(container, file);

      await waitFor(() => expect(onUploadSuccessful).toHaveBeenCalledWith(file));
      expect(upload).toHaveBeenCalledWith({ path: "folder/data.txt", file });
      expect(uploadFile).not.toHaveBeenCalled();
      expect(createOrReplaceUserResource).not.toHaveBeenCalled();
    });

    test("should not call onUploadSuccessful when the upload fails", async () => {
      const upload = vi.fn(() => Promise.reject(new Error("Upload failed")));
      const onUploadSuccessful = vi.fn();
      const { container } = render(
        <UploadFileButton
          upload={upload}
          path="data.txt"
          onUploadSuccessful={onUploadSuccessful}
        />,
      );

      await selectFile(container, file);

      await waitFor(() => expect(upload).toHaveBeenCalled());
      await waitFor(() => expect(screen.getByRole("button")).not.toHaveAttribute("disabled"));
      expect(onUploadSuccessful).not.toHaveBeenCalled();
    });
  });

  describe("study API", () => {
    test("should upload to the raw files of a filesystem study", async () => {
      vi.mocked(uploadFile).mockResolvedValue();
      const { container } = render(
        <UploadFileButton studyId="s1" studyStorageMode="filesystem" path="input/data.txt" />,
      );

      await selectFile(container, file);

      await waitFor(() =>
        expect(uploadFile).toHaveBeenCalledWith({
          studyId: "s1",
          path: "input/data.txt",
          file,
          createMissing: true,
        }),
      );
    });
  });
});

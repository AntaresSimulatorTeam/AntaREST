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

/**
 * Mocks the `text` method of the Blob prototype, which jsdom does not implement.
 *
 * This is needed to test components that read the content of a file as text
 * (e.g. `FileExplorer`). The mock reads the Blob with a `FileReader`, so tests can
 * use real Blobs created with `new Blob(["content"])`.
 *
 * @example
 * beforeEach(() => {
 *   mockBlobText();
 * });
 *
 * @see https://developer.mozilla.org/en-US/docs/Web/API/Blob/text
 */
export const mockBlob = () => {
  Blob.prototype.text = vi.fn(function (this: Blob) {
    return new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as string);
      reader.onerror = () => reject(reader.error);
      reader.readAsText(this);
    });
  });
};

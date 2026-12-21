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

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { FileContentQueryOptions } from "../../types";

/**
 * Reads the content of a file as text.
 *
 * @param options - The query options that read the original bytes of the file.
 * @returns The content query, and the text once decoded.
 */
function useFileText(options: FileContentQueryOptions) {
  const query = useQuery(options);
  const blob = query.data;
  const [decoded, setDecoded] = useState<{ blob: Blob; text: string } | null>(null);

  useEffect(() => {
    if (!blob) {
      return;
    }

    let isCurrent = true;

    blob.text().then((text) => {
      if (isCurrent) {
        setDecoded({ blob, text });
      }
    });

    return () => {
      isCurrent = false;
    };
  }, [blob]);

  // Ignore the text of a previous content (e.g. while a new upload is decoded)
  return { query, text: decoded?.blob === blob ? decoded?.text : undefined };
}

export default useFileText;

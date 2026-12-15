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

import { useMemo } from "react";
import ContentStatus from "../ContentStatus";
import type { ViewerProps } from "../types";
import useFileText from "../useFileText";

type JsonContent = { value: unknown } | { error: Error };

/**
 * Reads and parses the content of a JSON file.
 *
 * @param props - The viewer props.
 * @param props.contentQueryOptions - The query options that read the file.
 * @returns The rendered loading or error state while the JSON is not available, or the JSON.
 */
function useJsonContent({ contentQueryOptions }: Pick<ViewerProps, "contentQueryOptions">) {
  const { query, text } = useFileText(contentQueryOptions);

  const json = useMemo((): JsonContent | undefined => {
    if (text === undefined) {
      return undefined;
    }

    try {
      return { value: JSON.parse(text) };
    } catch (error) {
      return { error: error instanceof Error ? error : new Error(String(error)) };
    }
  }, [text]);

  if (!json) {
    return { status: <ContentStatus query={query} /> };
  }

  if ("error" in json) {
    return { status: <ContentStatus query={{ isError: true, error: json.error }} /> };
  }

  return { value: json.value };
}

export default useJsonContent;

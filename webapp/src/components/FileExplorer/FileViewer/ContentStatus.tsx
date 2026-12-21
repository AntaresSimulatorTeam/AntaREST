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

import SimpleLoader from "@/components/loaders/SimpleLoader";
import ErrorView from "@/components/page/ErrorView";
import { getErrorMessage } from "@/utils/apiUtils";
import type { UseQueryResult } from "@tanstack/react-query";

interface Props {
  query: Pick<UseQueryResult, "isError" | "error">;
}

/**
 * Displays the error of a content query, or a loader while the content is read.
 *
 * @param props - The component props.
 * @param props.query - The content query.
 * @returns The error view or the loader.
 */
function ContentStatus({ query }: Props) {
  if (query.isError) {
    return <ErrorView error={getErrorMessage(query.error)} />;
  }

  return <SimpleLoader />;
}

export default ContentStatus;

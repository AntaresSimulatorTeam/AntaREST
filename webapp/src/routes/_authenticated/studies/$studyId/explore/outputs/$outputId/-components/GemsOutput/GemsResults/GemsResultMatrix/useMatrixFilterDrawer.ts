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

import type { MatrixFilterHandle } from "@/components/Matrix/components/MatrixFilter/types";
import { useEffect, useState } from "react";

function useMatrixFilterDrawer(selectionKey: string, enabled: boolean) {
  const [filter, setFilter] = useState<MatrixFilterHandle | null>(null);
  const [pendingOpen, setPendingOpen] = useState<string>();

  // A click during a year change belongs only to the matrix being loaded.
  useEffect(() => {
    if (!pendingOpen) {
      return;
    }

    if (!enabled || pendingOpen !== selectionKey) {
      setPendingOpen(undefined);
    } else if (filter) {
      setPendingOpen(undefined);
      filter.toggleFilter();
    }
  }, [pendingOpen, selectionKey, enabled, filter]);

  ////////////////////////////////////////////////////////////////
  // Event Handlers
  ////////////////////////////////////////////////////////////////

  function handleOpen() {
    if (filter) {
      filter.toggleFilter();
    } else {
      setPendingOpen(selectionKey);
    }
  }

  return { ref: setFilter, active: filter?.active, handleOpen };
}

export default useMatrixFilterDrawer;

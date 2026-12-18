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

import type z from "zod";
import type { OutputParams } from "../types";
import type { gemsViewMatrixSchema, gemsViewsPreparationSchema, gemsViewsSchema } from "./schemas";

export type GemsViews = z.infer<typeof gemsViewsSchema>;

export type GemsViewsState =
  | { status: "READY"; views: GemsViews }
  | z.infer<typeof gemsViewsPreparationSchema>;

export type GemsViewMatrix = z.infer<typeof gemsViewMatrixSchema>;

export interface GemsViewMatrixSelection {
  viewId: string;
  metricLocation: string;
  timeGranularity: GemsViewMatrix["index"]["timeGranularity"];
  /** One-based Monte Carlo year. Omit for statistics across years. */
  mcYear?: number;
}

export type GemsViewMatrixParams = OutputParams & GemsViewMatrixSelection;

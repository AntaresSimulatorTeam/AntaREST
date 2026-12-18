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

import type { GemsViewMatrixSelection } from "@/services/api/studies/outputs/gemsViews/types";
import type { ResultStatus } from "./constants";

type ResultStatusValue = (typeof ResultStatus)[keyof typeof ResultStatus];

/** Only a complete selection can be used to request a matrix. */
export type ResultSelection =
  | { status: typeof ResultStatus.Ready; params: GemsViewMatrixSelection }
  | { status: Exclude<ResultStatusValue, typeof ResultStatus.Ready> };

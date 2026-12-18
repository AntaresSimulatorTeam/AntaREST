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

export const ResultStatus = {
  NoViews: "noViews",
  NoCategoryViews: "noCategoryViews",
  NoAggregations: "noAggregations",
  NoLocations: "noLocations",
  NoYears: "noYears",
  Ready: "ready",
} as const;

export const EMPTY_RESULT_MESSAGES = {
  [ResultStatus.NoViews]: "study.outputs.gems.noViews",
  [ResultStatus.NoCategoryViews]: "study.outputs.gems.noCategoryViews",
  [ResultStatus.NoAggregations]: "study.outputs.gems.noAggregations",
  [ResultStatus.NoLocations]: "study.outputs.gems.noLocations",
  [ResultStatus.NoYears]: "global.noData",
} as const;

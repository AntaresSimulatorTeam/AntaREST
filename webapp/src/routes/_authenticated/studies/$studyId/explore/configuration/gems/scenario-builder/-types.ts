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
 * Form representation of a scenario group.
 * Key is `mcScenario` as string, value is `timeSeriesIndex`
 */
export type ScenarioGroupForm = Record<string, number>;

/**
 * Form representation of all scenario groups.
 * Key is the scenario group name, value is the corresponding `ScenarioGroupForm`.
 */
export type ScenarioGroupsForm = Record<string, ScenarioGroupForm>;

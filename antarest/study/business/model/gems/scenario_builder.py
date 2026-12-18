# Copyright (c) 2026, RTE (https://www.rte-france.com)
#
# See AUTHORS.txt
#
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# SPDX-License-Identifier: MPL-2.0
#
# This file is part of the Antares project.
from typing import Annotated, TypeAlias

from pydantic import AfterValidator, ConfigDict, Field

from antarest.core.model import GemsId
from antarest.study.business.model.gems.base import GemsBaseModel

Year: TypeAlias = Annotated[int, Field(ge=0)]


class GemsScBuilderMapping(GemsBaseModel):
    """Associate a zero-based scenario with a one-based data-series column."""

    model_config = ConfigDict(extra="forbid")

    mc_scenario: Year
    time_series_index: Year


def _check_scenario_duplication(data: list[GemsScBuilderMapping]) -> list[GemsScBuilderMapping]:
    if len(data) != len({mapping.mc_scenario for mapping in data}):
        raise ValueError("Found duplicated scenario inside GEMS scenario builder")
    return sorted(data, key=lambda x: x.mc_scenario)


GemsScBuilderMappings: TypeAlias = Annotated[list[GemsScBuilderMapping], AfterValidator(_check_scenario_duplication)]


class GemsScenarioBuilder(GemsBaseModel):
    """Map each group's zero-based scenarios to zero-based data-series columns."""

    model_config = ConfigDict(extra="forbid")

    scenario_groups: dict[GemsId, GemsScBuilderMappings] = Field(default_factory=dict)


def fill_missing_years(data: GemsScBuilderMappings, nb_years: int) -> GemsScBuilderMappings:
    """
    GEMS scenario builder has default values for missing years, we should initialize them for the front-end
    """
    existing = {mapping.mc_scenario for mapping in data}

    new_mapping = data + [
        GemsScBuilderMapping(mc_scenario=year, time_series_index=year)
        for year in range(nb_years)
        if year not in existing
    ]
    new_mapping.sort(key=lambda x: x.mc_scenario)
    return new_mapping

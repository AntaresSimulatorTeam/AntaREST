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

from datetime import datetime, timedelta
from enum import StrEnum

from pydantic import AliasPath, ConfigDict, Field

from antarest.core.serde import AntaresBaseModel
from antarest.core.utils.string import to_kebab_case


class GemsTimeGranularity(StrEnum):
    HOUR = "hour"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"

    def count_periods(self, start: datetime, end: datetime) -> int:
        """
        Returns the number of whole periods of this granularity from `start` to `end`.
        """
        match self:
            case GemsTimeGranularity.YEAR:
                return end.year - start.year
            case GemsTimeGranularity.MONTH:
                return (end.year - start.year) * 12 + end.month - start.month
            case GemsTimeGranularity.WEEK:
                return (end - start) // timedelta(weeks=1)
            case GemsTimeGranularity.DAY:
                return (end - start) // timedelta(days=1)
            case GemsTimeGranularity.HOUR:
                return (end - start) // timedelta(hours=1)
            case _:
                raise ValueError(f"Unknown time granularity '{self}'")


class _GemsViewConfigAggregationPattern(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore", alias_generator=to_kebab_case)

    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewConfig(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore", alias_generator=to_kebab_case)

    id: str
    taxonomy_category: str = Field(validation_alias=AliasPath("scope", "location", "taxonomy-category"))
    aggregations_patterns: list[_GemsViewConfigAggregationPattern]

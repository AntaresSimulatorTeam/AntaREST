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

from datetime import datetime
from typing import TypeAlias

import pandas as pd
from pydantic import ConfigDict, Field
from pydantic.alias_generators import to_camel

from antarest.core.serde import AntaresBaseModel
from antarest.core.serde.np_array import NpArray
from antarest.study.business.model.gems.view import GemsTimeGranularity

ViewId: TypeAlias = str
# `(variable, unit, stat)`
GemsViewColumn: TypeAlias = tuple[str, str, str]


class GemsBreakdownProperties(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", alias_generator=to_camel)

    key: str
    values: list[str]


class GemsMetricLocation(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", alias_generator=to_camel)

    id: str
    metric_ids: dict[str, list[GemsBreakdownProperties]]


class GemsAggregationPattern(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", alias_generator=to_camel)

    id: str
    scenario: bool
    time_granularity: GemsTimeGranularity


class GemsViewLocations(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", alias_generator=to_camel)

    metrics_location: list[GemsMetricLocation]
    aggregation_patterns: list[GemsAggregationPattern]


class GemsTaxonomyViews(AntaresBaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid", alias_generator=to_camel)

    taxonomy: str
    view_ids: dict[ViewId, GemsViewLocations]


class GemsViewIndex(AntaresBaseModel):
    """
    Dates of the rows of a view matrix: row `i` is `start_date` plus `i * step_size` periods.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True, alias_generator=to_camel)

    start_date: datetime | None = Field(description="Date of the first row, null if undated or empty.")
    steps: int
    time_granularity: GemsTimeGranularity
    step_size: int = Field(description="Number of periods of the time granularity between two rows.")

    def as_datetime_list(self) -> pd.DatetimeIndex | list[str]:
        if self.start_date is None:
            raise ValueError("'start_date' being None, we cannot return a list of dates.")

        if self.time_granularity in {GemsTimeGranularity.HOUR, GemsTimeGranularity.DAY}:
            freq = f"{self.step_size}{self.time_granularity.value[0]}"
            return pd.date_range(start=self.start_date, periods=self.steps, freq=freq)
        elif self.time_granularity == GemsTimeGranularity.WEEK:
            frequency = pd.offsets.Week(n=self.step_size, weekday=self.start_date.weekday())
            return pd.date_range(start=self.start_date, periods=self.steps, freq=frequency)

        # Month and Year are not handled by pandas date_range nor by datetime.timedelta
        # For these 2 cases, we just return a list of strings
        elif self.time_granularity == GemsTimeGranularity.MONTH:
            starting_month = self.start_date.month
            starting_year = self.start_date.year
            return [f"{starting_year}-{starting_month + self.step_size * i:02d}" for i in range(self.steps)]
        else:
            starting_year = self.start_date.year
            return [f"{starting_year + self.step_size * i}" for i in range(self.steps)]


class GemsViewMatrix(AntaresBaseModel):
    """
    One location of a view as a matrix, shaped like the output matrices of `GET /raw`, plus the row index.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)

    index: GemsViewIndex
    columns: list[GemsViewColumn] = Field(description="`[variable, unit, stat]` triples")
    data: NpArray = Field(description="One row per step, one value per column, null if missing")


class GemsVariablesViewMatrix(AntaresBaseModel):
    """
    Represents data for all Monte Carlo years for a pair (metric_location, metric_id).
    One column per Monte Carlo year, one row per step of the Simulation.
    """

    model_config = ConfigDict(frozen=True, extra="forbid", arbitrary_types_allowed=True)

    index: GemsViewIndex
    columns: list[str] = Field(description="One column per scenario, named '0', '1', ...")
    data: NpArray

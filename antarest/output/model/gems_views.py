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

from collections.abc import Sequence
from dataclasses import dataclass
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

    def _offset(self) -> pd.DateOffset:
        match self.time_granularity:
            case GemsTimeGranularity.HOUR:
                return pd.DateOffset(hours=self.step_size)
            case GemsTimeGranularity.DAY:
                return pd.DateOffset(days=self.step_size)
            case GemsTimeGranularity.WEEK:
                return pd.DateOffset(weeks=self.step_size)
            case GemsTimeGranularity.MONTH:
                return pd.DateOffset(months=self.step_size)
            case GemsTimeGranularity.YEAR:
                return pd.DateOffset(years=self.step_size)
            case _:
                raise NotImplementedError(f"Unsupported time granularity: {self.time_granularity}")

    def as_pandas_timeindex(self) -> pd.DatetimeIndex:
        """Dates of the rows: `start_date + i * step_size` periods, for `i` in `[0, steps)`."""
        if self.start_date is None:
            raise ValueError("'start_date' is None: the view index is undated.")
        return pd.date_range(start=self.start_date, periods=self.steps, freq=self._offset())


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


@dataclass(frozen=True)
class GemsViewQuery:
    view_id: ViewId
    time_granularity: GemsTimeGranularity
    statistics: bool
    metric_locations: Sequence[str] = ()
    mc_years: Sequence[int] = ()
    metric_ids: Sequence[str] = ()

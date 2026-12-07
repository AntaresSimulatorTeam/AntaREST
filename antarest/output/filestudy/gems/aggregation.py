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

"""
Aggregation of the GEMS views of an output, shaped like the aggregation of legacy outputs.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

import polars as pl

from antarest.output.filestudy.aggregation import AREA_COL, CLUSTER_ID_COL, LINK_COL
from antarest.output.filestudy.gems.common import VIEW_DATE_COL
from antarest.output.filestudy.model import (
    MCYEAR_COL,
    TIME_ID_COL,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
    QueryFileType,
)
from antarest.study.business.model.gems.view import GemsTimeGranularity
from antarest.study.model import MatrixFrequency

LEGACY_TAXONOMY = "antares_legacy_taxonomy"
LINK_CATALOG = "antares_legacy_link_catalog"
AREA_CATALOGS: dict[str, str] = {
    MCIndAreasQueryFile.VALUES.value: "antares_legacy_area_catalog",
    MCIndAreasQueryFile.DETAILS.value: "antares_legacy_thermal_cluster_catalog",
    MCIndAreasQueryFile.DETAILS_ST_STORAGE.value: "antares_legacy_short_term_storage_catalog",
    MCIndAreasQueryFile.DETAILS_RES.value: "antares_legacy_renewable_cluster_catalog",
}
GRANULARITIES: dict[MatrixFrequency, GemsTimeGranularity] = {
    MatrixFrequency.HOURLY: GemsTimeGranularity.HOUR,
    MatrixFrequency.DAILY: GemsTimeGranularity.DAY,
    MatrixFrequency.WEEKLY: GemsTimeGranularity.WEEK,
    MatrixFrequency.MONTHLY: GemsTimeGranularity.MONTH,
    MatrixFrequency.ANNUAL: GemsTimeGranularity.YEAR,
}


@dataclass(frozen=True)
class GemsAggregationQuery:
    """
    The parameters of an aggregation endpoint, and what they mean for GEMS views.
    """

    query_file: QueryFileType
    frequency: MatrixFrequency
    ids_to_consider: Sequence[str]
    columns_names: Sequence[str]
    mc_years: Sequence[int] | None

    @property
    def is_link(self) -> bool:
        return isinstance(self.query_file, (MCIndLinksQueryFile, MCAllLinksQueryFile))

    @property
    def statistics(self) -> bool:
        """
        True for mc-all, i.e. a pattern with `scenario: true`.
        """
        return not isinstance(self.query_file, (MCIndAreasQueryFile, MCIndLinksQueryFile))

    @property
    def is_details(self) -> bool:
        return not self.is_link and self.query_file.value != MCIndAreasQueryFile.VALUES.value

    @property
    def catalog(self) -> str:
        return LINK_CATALOG if self.is_link else AREA_CATALOGS[self.query_file.value]

    @property
    def granularity(self) -> GemsTimeGranularity:
        return GRANULARITIES[self.frequency]

    @property
    def location_column(self) -> str:
        return LINK_COL if self.is_link else AREA_COL

    @property
    def id_columns(self) -> list[str]:
        cluster = [CLUSTER_ID_COL] if self.is_details else []
        year = [] if self.statistics else [MCYEAR_COL]
        return [self.location_column, *cluster, *year, TIME_ID_COL]


def time_id_expr(granularity: GemsTimeGranularity, start: datetime | None) -> pl.Expr:
    """
    1-based number of periods from `start`, the first date of the view file. An undated file has a single period.
    """
    if start is None:
        return pl.lit(1, dtype=pl.Int64)
    date = pl.col(VIEW_DATE_COL)
    elapsed = date - pl.lit(start)
    match granularity:
        case GemsTimeGranularity.HOUR:
            periods = elapsed.dt.total_hours()
        case GemsTimeGranularity.DAY:
            periods = elapsed.dt.total_days()
        case GemsTimeGranularity.WEEK:
            periods = elapsed.dt.total_days() // 7
        case GemsTimeGranularity.MONTH:
            periods = (date.dt.year().cast(pl.Int64) - start.year) * 12 + date.dt.month().cast(pl.Int64) - start.month
        case GemsTimeGranularity.YEAR:
            periods = date.dt.year().cast(pl.Int64) - start.year
        case _:
            raise ValueError(f"Unknown time granularity '{granularity}'")
    return (periods + 1).cast(pl.Int64)

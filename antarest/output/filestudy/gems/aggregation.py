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
from pathlib import Path

import polars as pl

from antarest.core.exceptions import InvalidGemsViewData, OutputAggregationError
from antarest.output.filestudy.aggregation import AREA_COL, CLUSTER_ID_COL, LINK_COL
from antarest.output.filestudy.gems.common import VIEW_DATE_COL, get_business_views_file
from antarest.output.filestudy.gems.views_materialization import parse_gems_view_configs
from antarest.output.filestudy.model import (
    MCYEAR_COL,
    TIME_ID_COL,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
    QueryFileType,
)
from antarest.output.model.gems_views import GemsAggregationPattern, GemsTaxonomyViews, GemsViewLocations, ViewId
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


@dataclass(frozen=True)
class SelectedView:
    """
    A view answering an aggregation query, with the file of its matching pattern.
    """

    view_id: ViewId
    file: Path
    metric_ids: frozenset[str]
    locations: frozenset[str]
    start_date: datetime | None


def select_views(
    output_dir: Path, output_id: str, views: list[GemsTaxonomyViews], query: GemsAggregationQuery
) -> list[SelectedView]:
    """
    Returns the materialized legacy-taxonomy views having metrics of the catalog of the query.

    Raises:
        OutputAggregationError: if no view uses the catalog, or if one of them has no pattern for the query.
        InvalidGemsViewData: if a view config or file is invalid.
    """
    materialized = {view_id: view for taxonomy in views for view_id, view in taxonomy.view_ids.items()}
    selected: list[SelectedView] = []
    missing: list[str] = []
    for config in parse_gems_view_configs(output_dir):
        view = materialized.get(config.id)
        metric_ids = frozenset(m.metric_id for m in config.metrics if m.catalog == query.catalog)
        if config.taxonomy != LEGACY_TAXONOMY or view is None or not metric_ids:
            continue
        pattern = _find_pattern(view, query)
        if pattern is None:
            available = ", ".join(_describe_pattern(p) for p in view.aggregation_patterns) or "none"
            missing.append(f"'{config.id}' (available: {available})")
            continue
        file = get_business_views_file(output_dir, config.id, pattern.id)
        locations = frozenset(location.id for location in view.metrics_location)
        selected.append(SelectedView(config.id, file, metric_ids, locations, _first_date(file)))
    if missing:
        wanted = f"{query.granularity} {'statistics' if query.statistics else 'per scenario'}"
        raise OutputAggregationError(output_id, f"no aggregation pattern '{wanted}' in views {'; '.join(missing)}")
    if not selected:
        raise OutputAggregationError(
            output_id, f"no materialized view of taxonomy '{LEGACY_TAXONOMY}' uses the catalog '{query.catalog}'"
        )
    return selected


def _find_pattern(view: GemsViewLocations, query: GemsAggregationQuery) -> GemsAggregationPattern | None:
    wanted = (query.granularity, query.statistics)
    return next((p for p in view.aggregation_patterns if (p.time_granularity, p.scenario) == wanted), None)


def _describe_pattern(pattern: GemsAggregationPattern) -> str:
    return f"{pattern.time_granularity} {'statistics' if pattern.scenario else 'per scenario'}"


def _first_date(file: Path) -> datetime | None:
    try:
        first: datetime | None = pl.scan_parquet(file, glob=False).select(pl.col(VIEW_DATE_COL).min()).collect().item()
    except (pl.exceptions.PolarsError, OSError) as e:
        raise InvalidGemsViewData(file.name, "the file is not a valid view file") from e
    return first

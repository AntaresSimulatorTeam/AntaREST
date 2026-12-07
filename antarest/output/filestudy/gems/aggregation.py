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

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import polars as pl

from antarest.core.exceptions import InvalidGemsViewData, OutputAggregationError
from antarest.output.filestudy.aggregation import AREA_COL, CLUSTER_ID_COL, LINK_COL
from antarest.output.filestudy.gems.business_views import read_view_rows
from antarest.output.filestudy.gems.common import (
    BREAKDOWN_PROPERTIES_COL,
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    METRIC_VALUE_COL,
    NAME_PROPERTY,
    SCENARIO_ID_COL,
    SCENARIO_STAT_COL,
    VIEW_DATE_COL,
    breakdown_label,
    get_business_views_file,
    parse_breakdown,
    sort_view_columns,
)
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
_LABEL_KEYS = [METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL, SCENARIO_STAT_COL]
_COLUMN_COL = "__column"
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


def aggregate_gems_output(
    output_dir: Path, output_id: str, views: list[GemsTaxonomyViews], query: GemsAggregationQuery
) -> Iterator[pl.DataFrame]:
    """
    Yields one dataframe per location, shaped like the aggregation of legacy outputs:
    the id columns then one column per metric, breakdown and statistic.

    Raises:
        OutputAggregationError: if no view answers the query, or if no data matches it.
        InvalidGemsViewData: if a view config or file is invalid.
    """
    selected = select_views(output_dir, output_id, views, query)
    has_data = False
    for location in _locations(selected, query.ids_to_consider):
        frame = _location_frame(selected, location, query)
        if frame.is_empty():
            continue
        has_data = True
        yield frame
    if not has_data:
        raise OutputAggregationError(output_id, "No output data matching the criteria were found")


def _locations(selected: list[SelectedView], ids_to_consider: Sequence[str]) -> list[str]:
    wanted = {location.lower() for location in ids_to_consider}
    locations = {location for view in selected for location in view.locations}
    return sorted(location for location in locations if not wanted or location.lower() in wanted)


def _location_frame(selected: list[SelectedView], location: str, query: GemsAggregationQuery) -> pl.DataFrame:
    frames = [_view_frame(view, location, query) for view in selected if location in view.locations]
    merged = frames[0]
    for frame in frames[1:]:
        new_columns = [column for column in frame.columns if column not in merged.columns]
        merged = merged.join(
            frame.select(*query.id_columns, *new_columns),
            on=query.id_columns,
            how="full",
            coalesce=True,
            nulls_equal=True,
        )
    return merged.sort(query.id_columns)


def _view_frame(view: SelectedView, location: str, query: GemsAggregationQuery) -> pl.DataFrame:
    rows = read_view_rows(view.file, _row_predicate(location, query))
    if view.start_date is not None:
        rows = rows.filter(pl.col(VIEW_DATE_COL).is_not_null())
    rows = rows.filter(pl.col(METRIC_ID_COL).is_in(list(view.metric_ids)))
    columns = _column_labels(view, rows, query)
    rows = rows.join(columns, on=_LABEL_KEYS, nulls_equal=True).with_columns(
        _id_expressions(location, view.start_date, query)
    )
    ids = rows.select(query.id_columns).unique()
    values = rows.filter(_metric_filter(query))
    if values.is_empty():
        return ids
    kept = set(values[_COLUMN_COL].to_list())
    ordered = [column for column in columns[_COLUMN_COL].unique(maintain_order=True).to_list() if column in kept]
    pivoted = values.pivot(on=_COLUMN_COL, index=query.id_columns, values=METRIC_VALUE_COL, aggregate_function="first")
    return ids.join(pivoted.select(*query.id_columns, *ordered), on=query.id_columns, how="left", nulls_equal=True)


def _row_predicate(location: str, query: GemsAggregationQuery) -> pl.Expr:
    predicate = pl.col(METRIC_LOCATION_COL) == location
    if not query.statistics and query.mc_years:
        predicate &= pl.col(SCENARIO_ID_COL).is_in([mc_year - 1 for mc_year in query.mc_years])
    return predicate


def _metric_filter(query: GemsAggregationQuery) -> pl.Expr:
    if not query.columns_names:
        return pl.lit(True)
    wanted = [name.lower() for name in query.columns_names]
    metric = pl.col(METRIC_ID_COL).str.to_lowercase()
    if query.statistics:
        return pl.any_horizontal(metric.str.contains(name, literal=True) for name in wanted)
    return metric.is_in(wanted)


def _id_expressions(location: str, start: datetime | None, query: GemsAggregationQuery) -> list[pl.Expr]:
    expressions = [
        pl.lit(location, dtype=pl.String).alias(query.location_column),
        time_id_expr(query.granularity, start).alias(TIME_ID_COL),
    ]
    if not query.statistics:
        expressions.append((pl.col(SCENARIO_ID_COL) + 1).cast(pl.Int64).alias(MCYEAR_COL))
    return expressions


def _column_labels(view: SelectedView, rows: pl.DataFrame, query: GemsAggregationQuery) -> pl.DataFrame:
    keys = sort_view_columns(rows.select(_LABEL_KEYS).unique())
    labels = [
        _column_label(view, metric_id, breakdown, stat, query.is_details) for metric_id, breakdown, stat in keys.rows()
    ]
    keys = keys.with_columns(pl.Series(_COLUMN_COL, [column for column, _ in labels], dtype=pl.String))
    if query.is_details:
        keys = keys.with_columns(pl.Series(CLUSTER_ID_COL, [cluster for _, cluster in labels], dtype=pl.String))
    return keys


def _column_label(
    view: SelectedView, metric_id: str, breakdown: str, stat: str | None, is_details: bool
) -> tuple[str, str | None]:
    pairs = parse_breakdown(breakdown)
    cluster = None
    if is_details:
        cluster = next((value for prop, value in pairs if prop == NAME_PROPERTY), None)
        if cluster is None:
            raise InvalidGemsViewData(
                view.file.name, f"the metric '{metric_id}' has no '{NAME_PROPERTY}' breakdown property for its cluster"
            )
        pairs = [(prop, value) for prop, value in pairs if prop != NAME_PROPERTY]
    column = breakdown_label(metric_id, [value for _, value in pairs])
    return (f"{column} {stat.upper()}" if stat else column), cluster

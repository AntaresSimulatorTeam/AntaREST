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
Reading of one location of a GEMS view as a matrix (file layout in `gems_view_files`).
"""

from pathlib import Path

import numpy as np
import polars as pl

from antarest.core.exceptions import (
    GemsViewMatrixNotFound,
    GemsViewNotFound,
    InvalidGemsVariablesRequest,
    InvalidGemsViewData,
)
from antarest.output.filestudy.gems.common import (
    BREAKDOWN_PROPERTIES_COL,
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    METRIC_VALUE_COL,
    SCENARIO_ID_COL,
    SCENARIO_STAT_COL,
    VIEW_DATE_COL,
    get_business_views_file,
    parse_breakdown_properties,
)
from antarest.output.filestudy.gems.units import UNITS_MAPPING
from antarest.output.model.gems_views import (
    GemsTaxonomyViews,
    GemsVariablesViewMatrix,
    GemsViewColumn,
    GemsViewIndex,
    GemsViewMatrix,
)
from antarest.study.business.model.gems.view import GemsTimeGranularity

_VIEW_FILE_SCHEMA = pl.Schema(
    {
        METRIC_ID_COL: pl.String(),
        METRIC_LOCATION_COL: pl.String(),
        BREAKDOWN_PROPERTIES_COL: pl.String(),
        VIEW_DATE_COL: pl.Datetime("us"),
        SCENARIO_ID_COL: pl.Int64(),
        METRIC_VALUE_COL: pl.Float64(),
        SCENARIO_STAT_COL: pl.String(),
    }
)


def get_view_matrix(
    output_dir: Path,
    output_id: str,
    views: list[GemsTaxonomyViews],
    view_id: str,
    time_granularity: GemsTimeGranularity,
    metric_location: str,
    mc_year: int | None,
) -> GemsViewMatrix:
    """
    Returns one location of a view as a matrix: the values of the 1-based `mc_year` (pattern with `scenario: false`),
    or without it the statistics across years (`scenario: true`). The pattern is looked up in `views`, the
    materialized views. A Monte Carlo year not in the file, or a location left out of the pattern by a
    `location-filter`, gives an empty matrix.

    Raises:
        GemsViewNotFound: if there is no view with this id.
        GemsViewMatrixNotFound: if there is no such pattern, location or file.
        InvalidGemsViewData: if the view file is invalid.
    """
    scenario = mc_year is None
    view_file = _find_view_file(output_dir, output_id, views, view_id, time_granularity, scenario, metric_location)
    location = pl.col(METRIC_LOCATION_COL) == metric_location
    year = pl.lit(True) if mc_year is None else pl.col(SCENARIO_ID_COL) == mc_year - 1
    index, rows = _get_index_and_rows(view_file, time_granularity, location & year)
    return _build_matrix(index, rows)


def get_variables_view_matrix(
    output_dir: Path,
    output_id: str,
    views: list[GemsTaxonomyViews],
    view_id: str,
    time_granularity: GemsTimeGranularity,
    metric_location: str,
    metric_id: str,
    breakdown_properties: dict[str, str] | None = None,
) -> GemsVariablesViewMatrix:
    view_file = _find_view_file(
        output_dir, output_id, views, view_id, time_granularity, False, metric_location, metric_id
    )
    predicate = (pl.col(METRIC_LOCATION_COL) == metric_location) & (pl.col(METRIC_ID_COL) == metric_id)
    index, rows = _get_index_and_rows(view_file, time_granularity, predicate)
    return _get_variables_matrix(index, rows, breakdown_properties)


def _get_variables_matrix(
    index: GemsViewIndex, rows: pl.DataFrame, breakdown_properties: dict[str, str] | None = None
) -> GemsVariablesViewMatrix:
    """
    Returns a matrix with one column per `scenario_id` (named "0", "1", ...) holding the `metric_value`s sorted by date.
    """
    if rows.is_empty():
        return GemsVariablesViewMatrix(index=index, columns=[], data=np.empty((0, 0)))

    file_has_breakdown_properties = (rows[BREAKDOWN_PROPERTIES_COL] != "{}").any()
    if not breakdown_properties and file_has_breakdown_properties:
        message = (
            f"column '{BREAKDOWN_PROPERTIES_COL}' contains non-empty values but no breakdown properties were given"
        )
        raise InvalidGemsVariablesRequest(message)

    if breakdown_properties and not file_has_breakdown_properties:
        message = f"breakdown properties were given but column '{BREAKDOWN_PROPERTIES_COL}' contains only empty values"
        raise InvalidGemsVariablesRequest(message)

    if breakdown_properties:
        # Filter rows based on the given breakdown properties to keep only the matching ones
        expected = breakdown_properties.items()
        mask = [expected <= parse_breakdown_properties(content).items() for content in rows[BREAKDOWN_PROPERTIES_COL]]
        rows = rows.filter(pl.Series(mask, dtype=pl.Boolean))
        if rows.is_empty():
            raise InvalidGemsVariablesRequest(
                f"no rows of column '{BREAKDOWN_PROPERTIES_COL}' match the breakdown properties {breakdown_properties}"
            )

    matrix = (
        rows.sort(VIEW_DATE_COL)
        .pivot(on=SCENARIO_ID_COL, index=VIEW_DATE_COL, values=METRIC_VALUE_COL)
        .drop(VIEW_DATE_COL)
    )

    # Sort columns by scenario and using integer sorting to have column "2" before "11"
    sorted_columns: list[str] = sorted(matrix.columns, key=int)
    matrix = matrix.select(sorted_columns)

    # Returns the pydantic object
    return GemsVariablesViewMatrix(index=index, columns=matrix.columns, data=matrix.to_numpy())


def _get_index_and_rows(
    view_file: Path, time_granularity: GemsTimeGranularity, predicate: pl.Expr
) -> tuple[GemsViewIndex, pl.DataFrame]:
    rows = _read_rows(view_file, predicate)
    if rows.is_empty():
        index = GemsViewIndex(start_date=None, steps=0, time_granularity=time_granularity, step_size=1)
        return index, pl.DataFrame()

    dates = rows[VIEW_DATE_COL].drop_nulls().unique().sort()
    if not dates.is_empty():
        # When only some rows in the matrix have a null view_date, we ignore them(as agreed with R&D team).
        rows = rows.filter(pl.col(VIEW_DATE_COL).is_not_null())

    index = _build_index(time_granularity, dates)
    return index, rows


def _build_matrix(index: GemsViewIndex, rows: pl.DataFrame) -> GemsViewMatrix:
    if rows.is_empty():
        return GemsViewMatrix(index=index, columns=[], data=np.empty((0, 0)))

    column_keys = [METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL, SCENARIO_STAT_COL]
    stat_order = pl.col(SCENARIO_STAT_COL).replace_strict({"exp": 0, "std": 1, "min": 2, "max": 3}, default=0)
    has_breakdown = pl.col(BREAKDOWN_PROPERTIES_COL) != "{}"
    columns = rows.select(column_keys).unique().sort(has_breakdown, BREAKDOWN_PROPERTIES_COL, METRIC_ID_COL, stat_order)
    matrix = (
        rows.join(columns.with_row_index("position"), on=column_keys, nulls_equal=True)
        .pivot(on="position", index=VIEW_DATE_COL, values=METRIC_VALUE_COL)
        .sort(VIEW_DATE_COL)
        .select(str(i) for i in range(columns.height))
    )
    return GemsViewMatrix(
        index=index,
        columns=[_column(metric_id, breakdown, stat) for metric_id, breakdown, stat in columns.rows()],
        data=matrix.to_numpy(),
    )


def _find_view_file(
    output_dir: Path,
    output_id: str,
    views: list[GemsTaxonomyViews],
    view_id: str,
    time_granularity: GemsTimeGranularity,
    scenario: bool,
    metric_location: str,
    metric_id: str | None = None,
) -> Path:
    view = next((taxonomy.view_ids[view_id] for taxonomy in views if view_id in taxonomy.view_ids), None)
    if view is None:
        raise GemsViewNotFound(output_id, view_id)
    # The GEMS spec allows one pattern per (time granularity, scenario)
    patterns = (
        p for p in view.aggregation_patterns if (p.time_granularity, p.scenario) == (time_granularity, scenario)
    )
    aggregation = next(patterns, None)
    if aggregation is None:
        raise GemsViewMatrixNotFound(
            f"Aggregation pattern with time granularity '{time_granularity}' and scenario '{str(scenario).lower()}'"
            f" not found in view '{view_id}'"
        )

    # Ensures the metric_location exists in the view.
    metric_loc = next((metric for metric in view.metrics_location if metric.id == metric_location), None)
    if not metric_loc:
        raise GemsViewMatrixNotFound(f"Location '{metric_location}' not found in view '{view_id}'")

    # Ensures the metric_id (if provided) exists in the view.
    if metric_id and metric_id not in metric_loc.metric_ids:
        raise GemsViewMatrixNotFound(
            f"Metric '{metric_id}' not found in location '{metric_location}' of view '{view_id}'"
        )

    return get_business_views_file(output_dir, view_id, aggregation.id)


def _read_rows(path: Path, predicate: pl.Expr) -> pl.DataFrame:
    try:
        return (
            pl.scan_parquet(
                path,
                glob=False,
                schema=_VIEW_FILE_SCHEMA,
                extra_columns="ignore",
                # `scenario_id` is UInt32 when built from Parquet tables, Int64 from CSV tables and in statistics
                cast_options=pl.ScanCastOptions(integer_cast="upcast"),
            )
            .filter(predicate)
            .collect()
        )
    except (pl.exceptions.PolarsError, OSError) as e:
        raise InvalidGemsViewData(path.name, "the file is not a valid view file") from e


def _build_index(granularity: GemsTimeGranularity, dates: pl.Series) -> GemsViewIndex:
    if dates.is_empty():
        return GemsViewIndex(start_date=None, steps=1, time_granularity=granularity, step_size=1)
    start = dates[0]
    # View dates are assumed to be evenly spaced.
    step_size = granularity.count_periods(start, dates[1]) if len(dates) > 1 else 1
    return GemsViewIndex(start_date=start, steps=len(dates), time_granularity=granularity, step_size=step_size)


def _column(metric_id: str, breakdown: str, stat: str | None) -> GemsViewColumn:
    """
    Returns the `[variable, unit, stat]` label of a column: the breakdown values, then the metric id.

    `_column("PSP", "{(technology,nuclear),(company,A)}", "exp")` gives `("nuclear / A / PSP", "MWh", "exp")`.
    `_column("OV_COST", "{}", None)` gives `("OV_COST", "Euro", "")`.
    """
    # Free-string values: `{(technology,battery (li-ion)),(company,A)}`
    pairs = [] if breakdown == "{}" else breakdown.removeprefix("{(").removesuffix(")}").split("),(")
    unit = UNITS_MAPPING.get(metric_id, "")
    return " / ".join([*(pair.partition(",")[2] for pair in pairs), metric_id]), unit, stat or ""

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

from collections.abc import Sequence, Set
from pathlib import Path

import polars as pl

from antarest.core.exceptions import GemsViewMatrixNotFound
from antarest.output.gems.business_views import find_pattern, find_view, scan_view_rows
from antarest.output.gems.common import (
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    SCENARIO_ID_COL,
    get_business_views_file,
)
from antarest.output.model.gems_views import GemsTaxonomyViews, GemsViewLocations, GemsViewQuery


def scan_view(output_dir: Path, output_id: str, views: list[GemsTaxonomyViews], query: GemsViewQuery) -> pl.LazyFrame:
    view = find_view(views, output_id, query.view_id)
    pattern = find_pattern(view, query.view_id, query.time_granularity, query.scenario)
    _check_filters(view, query)
    file = get_business_views_file(output_dir, query.view_id, pattern.id)
    return scan_view_rows(file).filter(_predicate(query))


def _check_filters(view: GemsViewLocations, query: GemsViewQuery) -> None:
    known_locations = {location.id for location in view.metrics_location}
    known_metrics = {metric_id for location in view.metrics_location for metric_id in location.metric_ids}
    _check_known("Locations", query.metric_locations, known_locations, query.view_id)
    _check_known("Metrics", query.metric_ids, known_metrics, query.view_id)
    _check_metrics_of_locations(view, query)


def _check_metrics_of_locations(view: GemsViewLocations, query: GemsViewQuery) -> None:
    if not query.metric_ids:
        return
    metrics_by_location = {location.id: set(location.metric_ids) for location in view.metrics_location}
    for location_id in sorted(set(query.metric_locations)):
        missing = sorted(set(query.metric_ids) - metrics_by_location[location_id])
        if missing:
            names = ", ".join(f"'{name}'" for name in missing)
            raise GemsViewMatrixNotFound(
                f"Metrics {names} not found in location '{location_id}' of view '{query.view_id}'"
            )


def _check_known(kind: str, wanted: Sequence[str], known: Set[str], view_id: str) -> None:
    unknown = sorted(set(wanted) - known)
    if unknown:
        names = ", ".join(f"'{name}'" for name in unknown)
        raise GemsViewMatrixNotFound(f"{kind} {names} not found in view '{view_id}'")


def _predicate(query: GemsViewQuery) -> pl.Expr:
    predicate = pl.lit(True)
    if query.metric_locations:
        predicate &= pl.col(METRIC_LOCATION_COL).is_in(list(query.metric_locations))
    if query.mc_years:
        predicate &= pl.col(SCENARIO_ID_COL).is_in([mc_year - 1 for mc_year in query.mc_years])
    if query.metric_ids:
        predicate &= pl.col(METRIC_ID_COL).is_in(list(query.metric_ids))
    return predicate

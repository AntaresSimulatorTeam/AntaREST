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

from pathlib import Path

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from antarest.core.exceptions import GemsViewMatrixNotFound
from antarest.output.gems.view_export import scan_view
from antarest.output.gems.views_materialization import extract_gems_views
from antarest.output.model.gems_views import GemsTaxonomyViews, GemsViewQuery
from antarest.study.business.model.gems.view import GemsTimeGranularity

HOUR = GemsTimeGranularity.HOUR
YEAR = GemsTimeGranularity.YEAR
COLUMNS = [
    "metric_id",
    "metric_location",
    "breakdown_properties",
    "view_date",
    "scenario_id",
    "metric_value",
    "scenario_stat",
]


@pytest.fixture
def views(gems_views_output_dir: Path) -> list[GemsTaxonomyViews]:
    return extract_gems_views(gems_views_output_dir)


def _file_rows(output_dir: Path, file_name: str) -> pl.DataFrame:
    return pl.read_parquet(output_dir / "views" / "output" / file_name).select(COLUMNS)


def test_scan_view_returns_the_rows_per_scenario(gems_views_output_dir: Path, views: list[GemsTaxonomyViews]) -> None:
    query = GemsViewQuery("view_storage", HOUR, scenario=False)
    rows = scan_view(gems_views_output_dir, "my-output", views, query).collect()
    assert rows.columns == COLUMNS
    assert rows.height == 24
    assert_frame_equal(rows, _file_rows(gems_views_output_dir, "view_storage--hourly_per_scenario.parquet"))


def test_scan_view_returns_the_statistics(gems_views_output_dir: Path, views: list[GemsTaxonomyViews]) -> None:
    query = GemsViewQuery("view_storage", YEAR, scenario=True)
    rows = scan_view(gems_views_output_dir, "my-output", views, query).collect()
    assert rows.height == rows["scenario_id"].null_count() == 16
    assert rows["scenario_stat"].unique().sort().to_list() == ["exp", "max", "min", "std"]


def test_scan_view_filters_locations_years_and_metrics(
    gems_views_output_dir: Path, views: list[GemsTaxonomyViews]
) -> None:
    query = GemsViewQuery(
        "view_area",
        HOUR,
        scenario=False,
        metric_locations=["area1_node"],
        mc_years=[1],
        metric_ids=["OV_COST", "DTG_BY_TECHNOLOGY"],
    )
    rows = scan_view(gems_views_output_dir, "my-output", views, query).collect()
    assert rows.height == 9
    assert rows["metric_location"].unique().to_list() == ["area1_node"]
    assert rows["scenario_id"].unique().to_list() == [0]
    assert rows["metric_id"].unique().sort().to_list() == ["DTG_BY_TECHNOLOGY", "OV_COST"]


def test_scan_view_of_a_year_not_simulated_has_no_rows(
    gems_views_output_dir: Path, views: list[GemsTaxonomyViews]
) -> None:
    query = GemsViewQuery("view_area", HOUR, scenario=False, mc_years=[3])
    rows = scan_view(gems_views_output_dir, "my-output", views, query).collect()
    assert rows.columns == COLUMNS
    assert rows.is_empty()


@pytest.mark.parametrize(
    ("query", "message"),
    [
        (
            GemsViewQuery("view_area", HOUR, scenario=False, metric_locations=["area1_node", "nowhere", "AREA2"]),
            "Locations 'AREA2', 'nowhere' not found in view 'view_area'",
        ),
        (
            GemsViewQuery("view_area", HOUR, scenario=False, metric_ids=["OV_COST", "FAKE"]),
            "Metrics 'FAKE' not found in view 'view_area'",
        ),
        (
            GemsViewQuery(
                "view_area",
                HOUR,
                scenario=False,
                metric_locations=["area1_node", "area2_node"],
                metric_ids=["LOAD", "MISC_NDG", "RES_GENERATION"],
            ),
            "Metrics 'RES_GENERATION' not found in location 'area1_node' of view 'view_area'",
        ),
        (
            GemsViewQuery(
                "view_area", HOUR, scenario=False, metric_locations=["area2_node"], metric_ids=["LOAD", "MISC_NDG"]
            ),
            "Metrics 'MISC_NDG' not found in location 'area2_node' of view 'view_area'",
        ),
    ],
)
def test_scan_view_with_unknown_filter_values(
    gems_views_output_dir: Path, views: list[GemsTaxonomyViews], query: GemsViewQuery, message: str
) -> None:
    with pytest.raises(GemsViewMatrixNotFound, match=message):
        scan_view(gems_views_output_dir, "my-output", views, query)

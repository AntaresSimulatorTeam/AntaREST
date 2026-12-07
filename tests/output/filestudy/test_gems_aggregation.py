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

import shutil
from datetime import datetime
from pathlib import Path

import polars as pl
import pytest

from antarest.core.exceptions import OutputAggregationError
from antarest.output.filestudy.gems.aggregation import GemsAggregationQuery, select_views, time_id_expr
from antarest.output.filestudy.gems.common import VIEW_DATE_COL
from antarest.output.filestudy.gems.views_materialization import extract_gems_views
from antarest.output.filestudy.model import (
    MCAllAreasQueryFile,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
    QueryFileType,
)
from antarest.study.business.model.gems.view import GemsTimeGranularity
from antarest.study.model import MatrixFrequency

HOUR = GemsTimeGranularity.HOUR
DAY = GemsTimeGranularity.DAY
WEEK = GemsTimeGranularity.WEEK
MONTH = GemsTimeGranularity.MONTH
YEAR = GemsTimeGranularity.YEAR


def _time_ids(granularity: GemsTimeGranularity, dates: list[datetime | None]) -> list[int]:
    frame = pl.DataFrame({VIEW_DATE_COL: dates}, schema={VIEW_DATE_COL: pl.Datetime("us")})
    return frame.select(time_id_expr(granularity, dates[0]).alias("t"))["t"].to_list()


def test_time_id_counts_periods_from_the_first_date() -> None:
    assert _time_ids(HOUR, [datetime(2026, 7, 15, 22), datetime(2026, 7, 15, 23), datetime(2026, 7, 16, 1)]) == [
        1,
        2,
        4,
    ]
    assert _time_ids(DAY, [datetime(2026, 12, 30), datetime(2026, 12, 31), datetime(2027, 1, 1)]) == [1, 2, 3]
    assert _time_ids(WEEK, [datetime(2026, 7, 15), datetime(2026, 7, 22), datetime(2026, 8, 5)]) == [1, 2, 4]
    assert _time_ids(MONTH, [datetime(2026, 11, 1), datetime(2026, 12, 1), datetime(2027, 2, 1)]) == [1, 2, 4]
    assert _time_ids(YEAR, [datetime(2026, 1, 1), datetime(2027, 1, 1)]) == [1, 2]


def test_time_id_of_an_undated_file_is_one() -> None:
    assert _time_ids(HOUR, [None]) == [1]


def _query(
    query_file: QueryFileType,
    frequency: MatrixFrequency = MatrixFrequency.HOURLY,
    ids: tuple[str, ...] = (),
    columns: tuple[str, ...] = (),
    mc_years: list[int] | None = None,
) -> GemsAggregationQuery:
    return GemsAggregationQuery(query_file, frequency, ids, columns, mc_years)


def test_query_catalog() -> None:
    assert _query(MCIndAreasQueryFile.VALUES).catalog == "antares_legacy_area_catalog"
    assert _query(MCAllLinksQueryFile.VALUES).catalog == "antares_legacy_link_catalog"
    assert _query(MCIndAreasQueryFile.DETAILS).catalog == "antares_legacy_thermal_cluster_catalog"
    assert _query(MCAllAreasQueryFile.DETAILS_ST_STORAGE).catalog == "antares_legacy_short_term_storage_catalog"
    assert _query(MCIndAreasQueryFile.DETAILS_RES).catalog == "antares_legacy_renewable_cluster_catalog"


def test_query_id_columns() -> None:
    assert _query(MCIndAreasQueryFile.VALUES).id_columns == ["area", "mcYear", "timeId"]
    assert _query(MCAllAreasQueryFile.VALUES).id_columns == ["area", "timeId"]
    assert _query(MCIndLinksQueryFile.VALUES).id_columns == ["link", "mcYear", "timeId"]
    assert _query(MCAllLinksQueryFile.VALUES).id_columns == ["link", "timeId"]
    assert _query(MCIndAreasQueryFile.DETAILS).id_columns == ["area", "cluster", "mcYear", "timeId"]
    assert _query(MCAllAreasQueryFile.DETAILS_RES).id_columns == ["area", "cluster", "timeId"]


def test_query_pattern() -> None:
    assert _query(MCIndAreasQueryFile.VALUES, MatrixFrequency.DAILY).granularity is DAY
    assert _query(MCAllAreasQueryFile.VALUES, MatrixFrequency.ANNUAL).granularity is YEAR
    assert _query(MCIndAreasQueryFile.VALUES).statistics is False
    assert _query(MCAllAreasQueryFile.VALUES).statistics is True


@pytest.fixture
def output_dir(gems_views_output_dir: Path, tmp_path: Path) -> Path:
    target = tmp_path / gems_views_output_dir.name
    shutil.copytree(gems_views_output_dir, target)
    return target


def _selected_ids(output_dir: Path, query: GemsAggregationQuery) -> list[str]:
    return [view.view_id for view in select_views(output_dir, "o", extract_gems_views(output_dir), query)]


def test_select_views_by_catalog(output_dir: Path) -> None:
    assert _selected_ids(output_dir, _query(MCIndAreasQueryFile.VALUES)) == ["view_area"]
    assert _selected_ids(output_dir, _query(MCIndAreasQueryFile.DETAILS)) == ["view_thermal"]
    assert _selected_ids(output_dir, _query(MCIndAreasQueryFile.DETAILS_ST_STORAGE)) == ["view_storage"]
    assert _selected_ids(output_dir, _query(MCIndLinksQueryFile.VALUES)) == ["view_link"]


def test_selected_view_keeps_only_the_metrics_of_the_catalog(output_dir: Path) -> None:
    [view] = select_views(output_dir, "o", extract_gems_views(output_dir), _query(MCIndAreasQueryFile.DETAILS))
    assert view.metric_ids == frozenset({"GENERATION", "MIN_GEN", "PROFIT", "NODU", "NP_COST"})
    assert view.locations == frozenset({"area1_node", "area2_node", "area3_node"})
    assert view.start_date == datetime(2026, 1, 1)


def test_select_views_without_the_pattern(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="view_area.*year statistics.*hour per scenario"):
        _selected_ids(output_dir, _query(MCIndAreasQueryFile.VALUES, MatrixFrequency.DAILY))


def test_select_views_without_view_on_the_catalog(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="antares_legacy_renewable_cluster_catalog"):
        _selected_ids(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))


def test_select_views_ignores_other_taxonomies(output_dir: Path) -> None:
    config = output_dir / "views/input/view_config_area.yml"
    config.write_text(config.read_text().replace("taxonomy: antares_legacy_taxonomy", "taxonomy: my_taxonomy"))
    with pytest.raises(OutputAggregationError, match="antares_legacy_area_catalog"):
        _selected_ids(output_dir, _query(MCIndAreasQueryFile.VALUES))


def test_select_views_ignores_views_not_materialized(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="antares_legacy_area_catalog"):
        select_views(output_dir, "o", [], _query(MCIndAreasQueryFile.VALUES))

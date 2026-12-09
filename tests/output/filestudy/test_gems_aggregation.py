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
import yaml

from antarest.core.exceptions import InvalidGemsViewData, OutputAggregationError
from antarest.output.filestudy.gems.aggregation import (
    GemsAggregationQuery,
    SelectedView,
    aggregate_gems_output,
    select_view,
    time_id_expr,
)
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


def test_query_view_id() -> None:
    assert _query(MCIndAreasQueryFile.VALUES).view_id == "view_area"
    assert _query(MCAllLinksQueryFile.VALUES).view_id == "view_link"
    assert _query(MCIndAreasQueryFile.DETAILS).view_id == "view_thermal"
    assert _query(MCAllAreasQueryFile.DETAILS_ST_STORAGE).view_id == "view_storage"
    assert _query(MCIndAreasQueryFile.DETAILS_RES).view_id == "view_renewable"


def test_query_id_columns() -> None:
    assert _query(MCIndAreasQueryFile.VALUES).id_columns == ["area", "mcYear", "timeId"]
    assert _query(MCAllAreasQueryFile.VALUES).id_columns == ["area", "timeId"]
    assert _query(MCIndLinksQueryFile.VALUES).id_columns == ["link", "mcYear", "timeId"]
    assert _query(MCAllLinksQueryFile.VALUES).id_columns == ["link", "timeId"]
    assert _query(MCIndAreasQueryFile.DETAILS).id_columns == ["area", "cluster", "mcYear", "timeId"]
    assert _query(MCAllAreasQueryFile.DETAILS_RES).id_columns == ["area", "cluster", "timeId"]


@pytest.fixture
def output_dir(gems_views_output_dir: Path, tmp_path: Path) -> Path:
    target = tmp_path / gems_views_output_dir.name
    shutil.copytree(gems_views_output_dir, target)
    return target


def _select(output_dir: Path, query: GemsAggregationQuery) -> SelectedView:
    return select_view(output_dir, "o", extract_gems_views(output_dir), query)


def test_select_view_without_the_pattern(output_dir: Path) -> None:
    with pytest.raises(
        OutputAggregationError, match="no aggregation pattern 'day per scenario' in view 'view_area'\\.$"
    ):
        _select(output_dir, _query(MCIndAreasQueryFile.VALUES, MatrixFrequency.DAILY))


def test_select_view_missing_from_the_output(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="view 'view_renewable' not found in the output"):
        _select(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))


def test_select_view_not_materialized(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="view 'view_area' not found in the output"):
        select_view(output_dir, "o", [], _query(MCIndAreasQueryFile.VALUES))


def _aggregate(output_dir: Path, query: GemsAggregationQuery) -> pl.DataFrame:
    frames = list(aggregate_gems_output(output_dir, "o", extract_gems_views(output_dir), query))
    return pl.concat(frames, how="diagonal_relaxed")


def test_aggregate_mc_ind_area_values(output_dir: Path) -> None:
    query = _query(MCIndAreasQueryFile.VALUES, ids=("AREA1_NODE",), columns=("ov_cost", "dtg_by_technology"))

    df = _aggregate(output_dir, query)

    assert df.columns == [
        "area",
        "mcYear",
        "timeId",
        "OV_COST",
        "gas / DTG_BY_TECHNOLOGY",
        "nuclear / DTG_BY_TECHNOLOGY",
    ]
    assert df["area"].unique().to_list() == ["area1_node"]
    assert df["mcYear"].to_list() == [1, 1, 1, 2, 2, 2]
    assert df["timeId"].to_list() == [1, 2, 3, 1, 2, 3]
    assert df["OV_COST"].to_list() == [3950350.0, 3959353.0, 2248783.0, 3436552.0, 3415545.0, 36815.0]
    assert df.row(0) == ("area1_node", 1, 1, 3950350.0, 324.0, 2930.0)


def test_aggregate_mc_all_area_values(output_dir: Path) -> None:
    query = _query(MCAllAreasQueryFile.VALUES, MatrixFrequency.ANNUAL, ids=("area1_node",), columns=("OV_COST",))

    df = _aggregate(output_dir, query)

    assert df.columns == ["area", "timeId", "OV_COST EXP", "OV_COST STD", "OV_COST MIN", "OV_COST MAX"]
    assert df.rows() == [("area1_node", 1, 3649555811.5, 995431972.5, 2654123839.0, 4644987784.0)]


def test_aggregate_mc_ind_link_values_of_one_year(output_dir: Path) -> None:
    query = _query(MCIndLinksQueryFile.VALUES, ids=("area1_area2_link",), columns=("FLOW_LIN",), mc_years=[1])

    df = _aggregate(output_dir, query)

    assert df.columns == ["link", "mcYear", "timeId", "FLOW_LIN"]
    assert df.rows() == [("area1_area2_link", 1, t, -200.0) for t in (1, 2, 3)]


def test_aggregate_all_locations_and_years(output_dir: Path) -> None:
    df = _aggregate(output_dir, _query(MCIndAreasQueryFile.VALUES))

    assert df["area"].unique().sort().to_list() == ["area1_node", "area2_node", "area3_node"]
    assert df.height == 3 * 2 * 3


def test_columns_filter_is_exact_in_mc_ind(output_dir: Path) -> None:
    df = _aggregate(output_dir, _query(MCIndAreasQueryFile.VALUES, ids=("area1_node",), columns=("cost",)))

    assert df.columns == ["area", "mcYear", "timeId"]
    assert df.height == 6


def test_columns_filter_is_a_substring_in_mc_all(output_dir: Path) -> None:
    query = _query(MCAllAreasQueryFile.VALUES, MatrixFrequency.ANNUAL, ids=("area1_node",), columns=("cost",))

    df = _aggregate(output_dir, query)

    assert {"OV_COST EXP", "OP_COST EXP", "NP_COST EXP"} <= set(df.columns)
    assert "LOAD EXP" not in df.columns


def test_aggregate_unknown_location(output_dir: Path) -> None:
    ids = ("AREA1_NODE", "not_existing_area", "another_missing_area")
    with pytest.raises(
        OutputAggregationError, match="unknown areas in view 'view_area': another_missing_area, not_existing_area"
    ):
        _aggregate(output_dir, _query(MCIndAreasQueryFile.VALUES, ids=ids))
    with pytest.raises(OutputAggregationError, match="unknown links in view 'view_link': not_existing_link"):
        _aggregate(output_dir, _query(MCIndLinksQueryFile.VALUES, ids=("not_existing_link",)))


def test_aggregate_unknown_year(output_dir: Path) -> None:
    with pytest.raises(OutputAggregationError, match="No output data matching the criteria"):
        _aggregate(output_dir, _query(MCIndAreasQueryFile.VALUES, mc_years=[3]))


SCHEMA = pl.Schema(
    {
        "metric_id": pl.String(),
        "metric_location": pl.String(),
        "breakdown_properties": pl.String(),
        "view_date": pl.Datetime("us"),
        "scenario_id": pl.Int64(),
        "metric_value": pl.Float64(),
        "scenario_stat": pl.String(),
    }
)
JAN_1 = datetime(2026, 1, 1)
PER_SCENARIO = ("hourly_per_scenario", "hour", False)

Row = tuple[str, str, str, datetime | None, int | None, float, str | None]


def _add_renewable_view(output_dir: Path, rows: list[Row]) -> None:
    pattern_id, granularity, scenario = PER_SCENARIO
    config = {
        "view": {
            "id": "view_renewable",
            "scope": {"location": {"taxonomy-category": "balance"}},
            "aggregations-patterns": [{"id": pattern_id, "time-granularity": granularity, "scenario": scenario}],
        }
    }
    (output_dir / "views/input/view_config_renewable.yml").write_text(yaml.safe_dump(config))
    frame = pl.DataFrame(rows, schema=SCHEMA, orient="row")
    frame.write_parquet(output_dir / f"views/output/view_renewable--{pattern_id}.parquet")


def test_aggregate_mc_all_thermal_details(output_dir: Path) -> None:
    query = _query(MCAllAreasQueryFile.DETAILS, MatrixFrequency.ANNUAL, ids=("area1_node",), columns=("GENERATION",))

    df = _aggregate(output_dir, query)

    assert df.columns == [
        "area",
        "cluster",
        "timeId",
        "GENERATION EXP",
        "GENERATION STD",
        "GENERATION MIN",
        "GENERATION MAX",
    ]
    assert df.rows() == [
        ("area1_node", "area1_thermal_gas", 1, 234221.5, 9476.5, 224745.0, 243698.0),
        ("area1_node", "area1_thermal_nuclear", 1, 2214318.0, 91982.0, 2122336.0, 2306300.0),
    ]


def test_aggregate_mc_ind_storage_details(output_dir: Path) -> None:
    query = _query(MCIndAreasQueryFile.DETAILS_ST_STORAGE, columns=("CASHFLOW",), mc_years=[2])

    df = _aggregate(output_dir, query)

    assert df.columns == ["area", "cluster", "mcYear", "timeId", "CASHFLOW"]
    assert df.rows() == [
        ("area3_node", "area3_short_term_storage_st", 2, 1, 35.0),
        ("area3_node", "area3_short_term_storage_st", 2, 2, 40.0),
        ("area3_node", "area3_short_term_storage_st", 2, 3, 5.0),
    ]


def test_details_other_breakdown_properties_name_the_column(output_dir: Path) -> None:
    _add_renewable_view(output_dir, [("GEN", "area1_node", "{(name,c1),(company,A)}", JAN_1, 0, 7.0, None)])

    df = _aggregate(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))

    assert df.columns == ["area", "cluster", "mcYear", "timeId", "A / GEN"]
    assert df.rows() == [("area1_node", "c1", 1, 1, 7.0)]


def test_details_without_name_is_invalid(output_dir: Path) -> None:
    _add_renewable_view(output_dir, [("GEN", "area1_node", "{(technology,wind)}", JAN_1, 0, 7.0, None)])

    with pytest.raises(InvalidGemsViewData, match="view_renewable--hourly_per_scenario.parquet"):
        _aggregate(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))


def test_undated_rows_are_ignored(output_dir: Path) -> None:
    rows: list[Row] = [
        ("GEN", "area1_node", "{(name,c1)}", JAN_1, 0, 7.0, None),
        ("UNDATED", "area1_node", "{(name,c1)}", None, None, 0.0, None),
    ]
    _add_renewable_view(output_dir, rows)

    df = _aggregate(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))

    assert df.columns == ["area", "cluster", "mcYear", "timeId", "GEN"]
    assert df.rows() == [("area1_node", "c1", 1, 1, 7.0)]

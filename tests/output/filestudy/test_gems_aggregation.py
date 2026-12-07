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
    aggregate_gems_output,
    select_views,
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
    with pytest.raises(OutputAggregationError, match="No output data matching the criteria"):
        _aggregate(output_dir, _query(MCIndAreasQueryFile.VALUES, ids=("unknown",)))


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
AREA_CATALOG = "antares_legacy_area_catalog"
RENEWABLE_CATALOG = "antares_legacy_renewable_cluster_catalog"

Row = tuple[str, str, str, datetime | None, int | None, float, str | None]


def _add_view(
    output_dir: Path,
    view_id: str,
    catalog: str,
    metrics: list[str],
    rows_by_pattern: dict[tuple[str, str, bool], list[Row]],
) -> None:
    config = {
        "view": {
            "id": view_id,
            "scope": {"location": {"taxonomy-category": "balance"}},
            "taxonomy": "antares_legacy_taxonomy",
            "aggregations-patterns": [
                {"id": pattern_id, "time-granularity": granularity, "scenario": scenario}
                for pattern_id, granularity, scenario in rows_by_pattern
            ],
            "metrics": [{"id": f"{catalog}.{metric}"} for metric in metrics],
        }
    }
    (output_dir / "views/input" / f"view_config_{view_id}.yml").write_text(yaml.safe_dump(config))
    for (pattern_id, _, _), rows in rows_by_pattern.items():
        frame = pl.DataFrame(rows, schema=SCHEMA, orient="row")
        frame.write_parquet(output_dir / "views/output" / f"{view_id}--{pattern_id}.parquet")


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
    rows: list[Row] = [("GEN", "area1_node", "{(name,c1),(company,A)}", JAN_1, 0, 7.0, None)]
    _add_view(output_dir, "view_renewable", RENEWABLE_CATALOG, ["GEN"], {PER_SCENARIO: rows})

    df = _aggregate(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))

    assert df.columns == ["area", "cluster", "mcYear", "timeId", "A / GEN"]
    assert df.rows() == [("area1_node", "c1", 1, 1, 7.0)]


def test_details_without_name_is_invalid(output_dir: Path) -> None:
    rows: list[Row] = [("GEN", "area1_node", "{(technology,wind)}", JAN_1, 0, 7.0, None)]
    _add_view(output_dir, "view_renewable", RENEWABLE_CATALOG, ["GEN"], {PER_SCENARIO: rows})

    with pytest.raises(InvalidGemsViewData, match="view_renewable--hourly_per_scenario.parquet"):
        _aggregate(output_dir, _query(MCIndAreasQueryFile.DETAILS_RES))


def test_views_on_the_same_catalog_are_merged(output_dir: Path) -> None:
    rows: list[Row] = [
        ("EXTRA", "area1_node", "{}", JAN_1, 0, 7.0, None),
        ("OV_COST", "area1_node", "{}", JAN_1, 0, -1.0, None),
    ]
    _add_view(output_dir, "view_costs", AREA_CATALOG, ["EXTRA", "OV_COST"], {PER_SCENARIO: rows})
    query = _query(MCIndAreasQueryFile.VALUES, ids=("area1_node",), columns=("OV_COST", "EXTRA"))

    df = _aggregate(output_dir, query)

    assert df.columns == ["area", "mcYear", "timeId", "OV_COST", "EXTRA"]
    assert df.row(0) == ("area1_node", 1, 1, 3950350.0, 7.0)
    assert df["EXTRA"].to_list()[1:] == [None] * 5


def test_merged_views_must_all_have_the_pattern(output_dir: Path) -> None:
    rows: list[Row] = [("EXTRA", "area1_node", "{}", JAN_1, 0, 7.0, None)]
    _add_view(output_dir, "view_costs", AREA_CATALOG, ["EXTRA"], {PER_SCENARIO: rows})

    with pytest.raises(OutputAggregationError, match="view_costs"):
        _aggregate(output_dir, _query(MCAllAreasQueryFile.VALUES, MatrixFrequency.ANNUAL))


def test_undated_rows_are_ignored(output_dir: Path) -> None:
    rows: list[Row] = [
        ("EXTRA", "area1_node", "{}", JAN_1, 0, 7.0, None),
        ("UNDATED", "area1_node", "{}", None, None, 0.0, None),
    ]
    _add_view(output_dir, "view_costs", AREA_CATALOG, ["EXTRA", "UNDATED"], {PER_SCENARIO: rows})
    query = _query(MCIndAreasQueryFile.VALUES, ids=("area1_node",), columns=("EXTRA", "UNDATED"))

    df = _aggregate(output_dir, query)

    assert "UNDATED" not in df.columns
    assert df["mcYear"].null_count() == 0

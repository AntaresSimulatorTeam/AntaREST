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
from typing import Any

import pytest
from pydantic import ValidationError

from antarest.output.filestudy.gems.views_materialization import (
    extract_gems_views,
    parse_gems_view_configs,
    read_metric_locations,
)
from antarest.study.business.model.gems.view import GemsTimeGranularity, GemsViewConfig


def test_parse_gems_view_configs(gems_views_output_dir: Path) -> None:
    configs = parse_gems_view_configs(gems_views_output_dir)

    # One config per `view_config_*.yml` file, sorted by file name
    assert [c.id for c in configs] == ["view_area", "view_link", "view_storage", "view_thermal"]
    assert [c.taxonomy_category for c in configs] == ["balance", "link", "balance", "balance"]
    assert [a.id for a in configs[0].aggregations_patterns] == ["annual_all_scenario", "hourly_per_scenario"]


def _view_config(time_granularity: str) -> dict[str, Any]:
    return {
        "id": "view",
        "scope": {"location": {"taxonomy-category": "balance"}},
        "aggregations-patterns": [{"id": "pattern", "scenario": True, "time-granularity": time_granularity}],
    }


def test_view_config_time_granularity() -> None:
    config = GemsViewConfig.model_validate(_view_config("week"))
    assert config.aggregations_patterns[0].time_granularity is GemsTimeGranularity.WEEK

    with pytest.raises(ValidationError):
        GemsViewConfig.model_validate(_view_config("quarter"))


@pytest.fixture
def view_configs(gems_views_output_dir: Path) -> dict[str, GemsViewConfig]:
    return {config.id: config for config in parse_gems_view_configs(gems_views_output_dir)}


def test_read_metric_locations(gems_views_output_dir: Path, view_configs: dict[str, GemsViewConfig]) -> None:
    # Locations are deduplicated and sorted
    area_metrics = read_metric_locations(gems_views_output_dir, view_configs["view_area"])
    metric_ids = [metric.id for metric in area_metrics]
    assert metric_ids == ["area1_node", "area2_node", "area3_node"]
    # Only the locations having a component of this kind appear
    storage_metrics = read_metric_locations(gems_views_output_dir, view_configs["view_storage"])
    assert [metric.id for metric in storage_metrics] == ["area3_node"]


def test_extract_gems_views(gems_views_output_dir: Path) -> None:
    views = extract_gems_views(gems_views_output_dir)

    assert [v.model_dump() for v in views] == [
        {
            "taxonomy": "balance",
            "view_ids": {
                "view_area": {
                    "aggregation_patterns": [
                        {"id": "annual_all_scenario", "scenario": True, "time_granularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "time_granularity": "hour"},
                    ],
                    "metrics_location": [
                        {
                            "id": "area1_node",
                            "metric_ids": {
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [{"key": "technology", "values": ["gas", "nuclear"]}],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MISC_NDG": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "PSP": [],
                                "RES_LOAD": [],
                                "ROW_BAL": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "UNSP_ENRG": [],
                            },
                        },
                        {
                            "id": "area2_node",
                            "metric_ids": {
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [
                                    {"key": "technology", "values": ["coal", "gas", "lignite", "oil"]}
                                ],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "RES_GENERATION": [{"key": "technology", "values": ["run_of_river", "solar", "wind"]}],
                                "RES_LOAD": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "UNSP_ENRG": [],
                            },
                        },
                        {
                            "id": "area3_node",
                            "metric_ids": {
                                "AVL_DTG": [],
                                "BALANCE": [],
                                "CO2_EMIS": [],
                                "DTG_BY_TECHNOLOGY": [{"key": "technology", "values": ["gas", "nuclear", "oil"]}],
                                "DTG_MRG": [],
                                "H_INFL": [],
                                "H_LEV": [],
                                "H_OVFL": [],
                                "H_PUMP": [],
                                "H_STOR": [],
                                "LOAD": [],
                                "LOLD": [],
                                "LOLP": [],
                                "MRG_PRICE": [],
                                "NH3_EMIS": [],
                                "NMVOC_EMIS": [],
                                "NODU": [],
                                "NOX_EMIS": [],
                                "NPCAP_HOURS": [],
                                "NP_COST": [],
                                "OP1_EMIS": [],
                                "OP2_EMIS": [],
                                "OP3_EMIS": [],
                                "OP4_EMIS": [],
                                "OP5_EMIS": [],
                                "OP_COST": [],
                                "OV_COST": [],
                                "PM10_EMIS": [],
                                "PM2_5_EMIS": [],
                                "PM5_EMIS": [],
                                "RES_LOAD": [],
                                "SO2_EMIS": [],
                                "SPIL_ENRG": [],
                                "STS_INJECTION": [{"key": "technology", "values": ["other1"]}],
                                "STS_LEVEL": [{"key": "technology", "values": ["other1"]}],
                                "STS_WITHDRAWAL": [{"key": "technology", "values": ["other1"]}],
                                "UNSP_ENRG": [],
                            },
                        },
                    ],
                },
                "view_storage": {
                    "aggregation_patterns": [
                        {"id": "annual_all_scenario", "scenario": True, "time_granularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "time_granularity": "hour"},
                    ],
                    "metrics_location": [
                        {
                            "id": "area3_node",
                            "metric_ids": {
                                "CASHFLOW": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "LEVELS": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "P_INJECTION": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "P_WITHDRAWAL": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                            },
                        }
                    ],
                },
                "view_thermal": {
                    "aggregation_patterns": [
                        {"id": "annual_all_scenario", "scenario": True, "time_granularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "time_granularity": "hour"},
                    ],
                    "metrics_location": [
                        {
                            "id": "area1_node",
                            "metric_ids": {
                                "GENERATION": [
                                    {"key": "name", "values": ["area1_thermal_gas", "area1_thermal_nuclear"]}
                                ],
                                "MIN_GEN": [{"key": "name", "values": ["area1_thermal_gas", "area1_thermal_nuclear"]}],
                                "NODU": [{"key": "name", "values": ["area1_thermal_gas", "area1_thermal_nuclear"]}],
                                "NP_COST": [{"key": "name", "values": ["area1_thermal_gas", "area1_thermal_nuclear"]}],
                                "PROFIT": [{"key": "name", "values": ["area1_thermal_gas", "area1_thermal_nuclear"]}],
                            },
                        },
                        {
                            "id": "area2_node",
                            "metric_ids": {
                                "GENERATION": [
                                    {
                                        "key": "name",
                                        "values": [
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    }
                                ],
                                "MIN_GEN": [
                                    {
                                        "key": "name",
                                        "values": [
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    }
                                ],
                                "NODU": [
                                    {
                                        "key": "name",
                                        "values": [
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    }
                                ],
                                "NP_COST": [
                                    {
                                        "key": "name",
                                        "values": [
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    }
                                ],
                                "PROFIT": [
                                    {
                                        "key": "name",
                                        "values": [
                                            "area2_thermal_coal",
                                            "area2_thermal_gas",
                                            "area2_thermal_lignite",
                                            "area2_thermal_oil",
                                        ],
                                    }
                                ],
                            },
                        },
                        {
                            "id": "area3_node",
                            "metric_ids": {
                                "GENERATION": [
                                    {
                                        "key": "name",
                                        "values": ["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    }
                                ],
                                "MIN_GEN": [
                                    {
                                        "key": "name",
                                        "values": ["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    }
                                ],
                                "NODU": [
                                    {
                                        "key": "name",
                                        "values": ["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    }
                                ],
                                "NP_COST": [
                                    {
                                        "key": "name",
                                        "values": ["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    }
                                ],
                                "PROFIT": [
                                    {
                                        "key": "name",
                                        "values": ["area3_thermal_gas", "area3_thermal_nuclear", "area3_thermal_oil"],
                                    }
                                ],
                            },
                        },
                    ],
                },
            },
        },
        {
            "taxonomy": "link",
            "view_ids": {
                "view_link": {
                    "aggregation_patterns": [
                        {"id": "annual_all_scenario", "scenario": True, "time_granularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "time_granularity": "hour"},
                    ],
                    "metrics_location": [
                        {
                            "id": "area1_area2_link",
                            "metric_ids": {
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        },
                        {
                            "id": "area1_area3_link",
                            "metric_ids": {
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        },
                        {
                            "id": "area2_area3_link",
                            "metric_ids": {
                                "CONG_FEE_ABS": [],
                                "CONG_FEE_ALG": [],
                                "CONG_PROB_DIR": [],
                                "CONG_PROB_INDIR": [],
                                "FLOW_LIN": [],
                                "HURDLE_COST": [],
                                "LOOP_FLOW": [],
                                "MARG_COST": [],
                                "UCAP_LIN": [],
                            },
                        },
                    ],
                }
            },
        },
    ]

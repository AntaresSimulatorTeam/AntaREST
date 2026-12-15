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

import io
import zipfile
from pathlib import Path

import pandas as pd
import polars as pl
import pytest
from polars.testing import assert_frame_equal
from starlette.testclient import TestClient

from antarest.core.tasks.model import TaskStatus
from tests.integration.utils import wait_task_completion
from tests.test_helpers.download import download_to_bytes


def _import_output(
    client: TestClient,
    internal_study_id: str,
    gems_views_output_dir: Path,
    output_storage: str | None = None,
    materialize: bool = False,
) -> str:
    """
    Imports the GEMS views output for a given study.
    If called with materialize=True, the output will be materialized.
    Returns the output ID when materialize=False, otherwise returns the URL to the materialized views.
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for path in gems_views_output_dir.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(gems_views_output_dir).as_posix())
    buffer.seek(0)

    res = client.post(
        f"/v1/studies/{internal_study_id}/output",
        files={"output": buffer},
        params={"storage_type": output_storage} if output_storage else None,
    )
    assert res.status_code == 202, res.json()
    output_id = res.json()

    if not materialize:
        assert isinstance(output_id, str)
        return output_id

    else:
        views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"
        task = wait_task_completion(client, None, client.post(f"{views_url}/materialize").json())
        assert task.status == TaskStatus.COMPLETED
        return views_url


def test_output_gems_views(
    user_client: TestClient, internal_study_id: str, gems_views_output_dir: Path, tmp_path: Path
) -> None:
    client = user_client
    output_id = _import_output(client, internal_study_id, gems_views_output_dir)

    res = client.get(f"/v1/studies/{internal_study_id}/outputs")
    assert res.status_code == 200, res.json()
    output_types = {output["id"]: output["outputType"] for output in res.json()}
    assert output_types[output_id] == "GEMS_VIEWS"
    assert output_types["20201014-1427eco"] == "LEGACY"

    url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"

    # Ensures asking for the views before they were materialized returns a HTTP 404 with a status `NOT_FOUND`
    res = client.get(url)
    assert res.json() == {"status": "NOT_FOUND", "task_id": None}
    assert res.status_code == 404
    # Materialize the views
    task_id = client.post(f"{url}/materialize").json()
    res = client.get(url)
    if res.status_code == 404:
        assert res.json() == {"status": "IN_PROGRESS", "task_id": task_id}
    else:
        assert res.status_code == 200
    # Wait for materializing to end
    task = wait_task_completion(client, None, task_id)
    assert task.status == TaskStatus.COMPLETED
    # Asks for the views. This time, it should succeed.
    res = client.get(url)
    assert res.status_code == 200, res.json()
    assert res.json() == [
        {
            "taxonomy": "balance",
            "viewIds": {
                "view_area": {
                    "aggregationPatterns": [
                        {"id": "annual_all_scenario", "scenario": True, "timeGranularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "timeGranularity": "hour"},
                    ],
                    "metricsLocation": [
                        {
                            "id": "area1_node",
                            "metricIds": {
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
                            "metricIds": {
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
                            "metricIds": {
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
                    "aggregationPatterns": [
                        {"id": "annual_all_scenario", "scenario": True, "timeGranularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "timeGranularity": "hour"},
                    ],
                    "metricsLocation": [
                        {
                            "id": "area3_node",
                            "metricIds": {
                                "CASHFLOW": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "LEVELS": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "P_INJECTION": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                                "P_WITHDRAWAL": [{"key": "name", "values": ["area3_short_term_storage_st"]}],
                            },
                        }
                    ],
                },
                "view_thermal": {
                    "aggregationPatterns": [
                        {"id": "annual_all_scenario", "scenario": True, "timeGranularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "timeGranularity": "hour"},
                    ],
                    "metricsLocation": [
                        {
                            "id": "area1_node",
                            "metricIds": {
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
                            "metricIds": {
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
                            "metricIds": {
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
            "viewIds": {
                "view_link": {
                    "aggregationPatterns": [
                        {"id": "annual_all_scenario", "scenario": True, "timeGranularity": "year"},
                        {"id": "hourly_per_scenario", "scenario": False, "timeGranularity": "hour"},
                    ],
                    "metricsLocation": [
                        {
                            "id": "area1_area2_link",
                            "metricIds": {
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
                            "metricIds": {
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
                            "metricIds": {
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

    # Once computed, the views do not depend on the parquet files anymore
    expected_views = res.json()
    parquet_files = list((tmp_path / "ext_workspace/STA-mini/output" / output_id / "views/output").glob("*.parquet"))
    assert len(parquet_files) == 8
    for parquet_file in parquet_files:
        parquet_file.unlink()
    res = client.get(url)
    assert res.status_code == 200, res.json()
    assert res.json() == expected_views

    # Try to materialize even if the views are already in the database. Should raise an exception
    res = client.post(f"{url}/materialize")
    assert res.status_code == 417, res.json()
    assert res.json() == {
        "description": "The output GEMS views are already materialized in DB",
        "exception": "HTTPException",
    }

    # Legacy output
    legacy_url = f"/v1/studies/{internal_study_id}/outputs/20201014-1427eco/gems-views"
    for res in (client.get(legacy_url), client.post(f"{legacy_url}/materialize")):
        assert res.status_code == 404, res.json()
        assert res.json()["exception"] == "OutputGemsViewsNotFound"

    # Archived output
    res = client.post(f"/v1/studies/{internal_study_id}/outputs/{output_id}/_archive")
    assert res.status_code == 200, res.json()
    task = wait_task_completion(client, None, res.json())
    assert task.status == TaskStatus.COMPLETED
    for res in (client.get(url), client.post(f"{url}/materialize")):
        assert res.status_code == 400, res.json()
        assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"


@pytest.mark.parametrize("output_storage", ["IN_STUDY_FILE_TREE", "OUT_OF_STUDY_FILE_TREE"])
def test_output_gems_view_matrix(
    user_client: TestClient,
    internal_study_id: str,
    gems_views_output_dir: Path,
    output_storage: str,
) -> None:
    client = user_client
    output_id = _import_output(client, internal_study_id, gems_views_output_dir, output_storage)
    outputs = client.get(f"/v1/studies/{internal_study_id}/outputs").json()
    assert next(output for output in outputs if output["id"] == output_id)["storageType"] == output_storage
    views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"
    matrix_url = f"{views_url}/view_storage/matrix"
    synthesis = {"time_granularity": "year", "metric_location": "area3_node"}
    year_2 = {"time_granularity": "hour", "metric_location": "area3_node", "mc_year": 2}
    variables_url = f"{views_url}/view_storage/variables-views/data"
    variables = {"time_granularity": "hour", "metric_location": "area3_node", "metric_id": "CASHFLOW"}

    # The matrix needs the views to be materialized
    for res in (client.get(matrix_url, params=synthesis), client.get(variables_url, params=variables)):
        assert res.status_code == 404, res.json()
        assert res.json()["exception"] == "GemsViewsNotMaterialized"
    task = wait_task_completion(client, None, client.post(f"{views_url}/materialize").json())
    assert task.status == TaskStatus.COMPLETED

    # Statistics across Monte Carlo years
    res = client.get(matrix_url, params=synthesis)
    assert res.status_code == 200, res.json()
    matrix = res.json()
    assert matrix["index"] == {"startDate": "2026-01-01T00:00:00", "steps": 1, "timeGranularity": "year", "stepSize": 1}
    assert matrix["columns"][0] == ["area3_short_term_storage_st / CASHFLOW", "Euro", "exp"]
    assert len(matrix["columns"]) == len(matrix["data"][0]) == 16
    assert matrix["data"][0][0] == 5145405.5

    # One Monte Carlo year
    res = client.get(matrix_url, params=year_2)
    assert res.status_code == 200, res.json()
    matrix = res.json()
    assert matrix["index"] == {"startDate": "2026-01-01T00:00:00", "steps": 3, "timeGranularity": "hour", "stepSize": 1}
    assert matrix["data"][0][0] == 35.0
    # Ensures units are filled with the right values and columns are in the right order
    assert matrix["columns"] == [
        ["area3_short_term_storage_st / CASHFLOW", "Euro", ""],
        ["area3_short_term_storage_st / LEVELS", "MWh", ""],
        ["area3_short_term_storage_st / P_INJECTION", "MWh", ""],
        ["area3_short_term_storage_st / P_WITHDRAWAL", "MWh", ""],
    ]

    # Year not simulated: an empty matrix
    res = client.get(matrix_url, params={**year_2, "mc_year": 3})
    assert res.status_code == 200, res.json()
    assert res.json() == {
        "index": {"startDate": None, "steps": 0, "timeGranularity": "hour", "stepSize": 1},
        "columns": [],
        "data": [],
    }

    # No daily pattern
    res = client.get(matrix_url, params={**synthesis, "time_granularity": "day"})
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "GemsViewMatrixNotFound"

    # No annual per-scenario pattern
    res = client.get(matrix_url, params={**synthesis, "mc_year": 1})
    assert res.status_code == 404, res.json()
    expected_error_msg = (
        "Aggregation pattern with time granularity 'year' and scenario 'false' not found in view 'view_storage'"
    )
    assert res.json()["description"] == expected_error_msg
    # The variables view reads the per-scenario patterns: there is no annual one
    res = client.get(variables_url, params={**variables, "time_granularity": "year"})
    assert res.status_code == 404, res.json()
    assert res.json()["description"] == expected_error_msg

    # Location not in the view: only `area3_node` has a storage
    res = client.get(matrix_url, params={**synthesis, "metric_location": "area1_node"})
    assert res.status_code == 404, res.json()
    expected_error_msg = "Location 'area1_node' not found in view 'view_storage'"
    assert res.json()["description"] == expected_error_msg
    res = client.get(variables_url, params={**variables, "metric_location": "area1_node"})
    assert res.status_code == 404, res.json()
    assert res.json()["description"] == expected_error_msg

    # Metric not in the location
    res = client.get(variables_url, params={**variables, "metric_id": "fake"})
    assert res.status_code == 404, res.json()
    assert res.json()["description"] == "Metric 'fake' not found in location 'area3_node' of view 'view_storage'"

    # Legacy output
    base_url = f"/v1/studies/{internal_study_id}/outputs/20201014-1427eco/gems-views/view_storage"
    res = client.get(f"{base_url}/matrix", params=synthesis)
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "OutputGemsViewsNotFound"
    res = client.get(f"{base_url}/variables-views/data", params=variables)
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "OutputGemsViewsNotFound"

    # Archived output
    res = client.post(f"/v1/studies/{internal_study_id}/outputs/{output_id}/_archive")
    assert res.status_code == 200, res.json()
    task = wait_task_completion(client, None, res.json())
    assert task.status == TaskStatus.COMPLETED
    for res in (client.get(matrix_url, params=synthesis), client.get(variables_url, params=variables)):
        assert res.status_code == 400, res.json()
        assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"


@pytest.mark.parametrize("output_storage", ["IN_STUDY_FILE_TREE", "OUT_OF_STUDY_FILE_TREE"])
def test_variables(
    user_client: TestClient,
    internal_study_id: str,
    gems_views_output_dir: Path,
    output_storage: str,
) -> None:
    client = user_client
    views_url = _import_output(client, internal_study_id, gems_views_output_dir, output_storage, materialize=True)
    variables_data_url = f"{views_url}/view_storage/variables-views/data"
    params = {"time_granularity": "hour", "metric_location": "area3_node"}

    matrix_index = {"startDate": "2026-01-01T00:00:00", "steps": 3, "timeGranularity": "hour", "stepSize": 1}

    # One column per Monte Carlo year (0-based `scenario_id`), values sorted by date
    breakdown_params = {**params, "breakdown_properties": '{"name": "area3_short_term_storage_st"}'}
    res = client.get(variables_data_url, params={**breakdown_params, "metric_id": "CASHFLOW"})
    assert res.status_code == 200, res.json()
    assert res.json() == {
        "index": matrix_index,
        "columns": ["0", "1"],
        "data": [[686.0, 35.0], [319.0, 40.0], [5.0, 5.0]],
    }

    # Another metric
    res = client.get(variables_data_url, params={**breakdown_params, "metric_id": "LEVELS"})
    assert res.status_code == 200, res.json()
    assert res.json() == {
        "index": matrix_index,
        "columns": ["0", "1"],
        "data": [[5000.0, 5000.0], [5000.0, 5000.0], [5000.0, 5000.0]],
    }

    # `view_area` file with a metric that has no breakdown
    variables_data_url = f"{views_url}/view_area/variables-views/data"
    res = client.get(variables_data_url, params={**params, "metric_id": "OV_COST"})
    assert res.status_code == 200, res.json()
    assert res.json() == {
        "index": matrix_index,
        "columns": ["0", "1"],
        "data": [[408255.0, 160701.0], [165491.0, 146431.0], [158576.0, 129216.0]],
    }

    # `view_area` file with a metric that has a breakdown
    breakdown_params = {**params, "metric_id": "DTG_BY_TECHNOLOGY", "breakdown_properties": '{"technology": "nuclear"}'}
    res = client.get(variables_data_url, params=breakdown_params)
    assert res.status_code == 200, res.json()
    assert res.json() == {
        "index": matrix_index,
        "columns": ["0", "1"],
        "data": [[33098.0, 32140.0], [33098.0, 29286.0], [31715.0, 25843.0]],
    }


def test_variables_error_cases(user_client: TestClient, internal_study_id: str, gems_views_output_dir: Path) -> None:
    client = user_client
    views_url = _import_output(client, internal_study_id, gems_views_output_dir, materialize=True)
    variables_data_url = f"{views_url}/view_storage/variables-views/data"
    params = {"time_granularity": "hour", "metric_location": "area3_node"}

    # No breakdown but were needed
    res = client.get(variables_data_url, params={**params, "metric_id": "CASHFLOW"})
    assert res.status_code == 417
    assert res.json() == {
        "exception": "InvalidGemsVariablesRequest",
        "description": "No breakdown properties were given for metric 'CASHFLOW' even if they are mandatory for it",
    }

    # Breakdown with a key that does not exist
    error_params = {
        **params,
        "breakdown_properties": '{"non_existent_key": "area3_short_term_storage_st"}',
        "metric_id": "CASHFLOW",
    }
    res = client.get(variables_data_url, params=error_params)
    assert res.status_code == 417
    assert res.json() == {
        "exception": "InvalidGemsVariablesRequest",
        "description": "breakdown property 'non_existent_key' is not defined in the metric 'CASHFLOW'",
    }

    # Breakdown with a value that does not exist
    error_params = {
        **params,
        "breakdown_properties": '{"name": "non_existing_name"}',
        "metric_id": "CASHFLOW",
    }
    res = client.get(variables_data_url, params=error_params)
    assert res.status_code == 417
    assert res.json() == {
        "exception": "InvalidGemsVariablesRequest",
        "description": "breakdown property value 'non_existing_name' does not exist for key 'name' and metric 'CASHFLOW'",
    }

    # Breakdown with 1 good key and with a 2nd one that does not exist
    error_params = {
        **params,
        "breakdown_properties": '{"name": "area3_short_term_storage_st", "non_existent_key": "value"}',
        "metric_id": "CASHFLOW",
    }
    res = client.get(variables_data_url, params=error_params)
    assert res.status_code == 417
    assert res.json() == {
        "exception": "InvalidGemsVariablesRequest",
        "description": "breakdown property 'non_existent_key' is not defined in the metric 'CASHFLOW'",
    }

    # Provide a breakdown on a metric_id that does not have one
    error_params = {**params, "breakdown_properties": '{"name": "foo"}', "metric_id": "OV_COST"}
    res = client.get(f"{views_url}/view_area/variables-views/data", params=error_params)
    assert res.status_code == 417
    assert res.json() == {
        "exception": "InvalidGemsVariablesRequest",
        "description": "breakdown properties were given for metric 'OV_COST' but it does not have any",
    }


def test_variables_export(user_client: TestClient, internal_study_id: str, gems_views_output_dir: Path) -> None:
    client = user_client
    views_url = _import_output(client, internal_study_id, gems_views_output_dir, materialize=True)
    params = {"time_granularity": "hour", "metric_location": "area3_node"}
    breakdown_params = {**params, "breakdown_properties": '{"name": "area3_short_term_storage_st"}'}

    # Export the variables view in different formats. The content is not checked, only the response status and headers.
    export_url = f"{views_url}/view_storage/variables-views/export"
    for export_format in ("xlsx", "tsv", "csv", "parquet"):
        res = client.get(
            export_url, params={**breakdown_params, "metric_id": "CASHFLOW", "export_format": export_format}
        )
        assert res.status_code == 200, res.json()
        content_type = res.headers["content-type"]

        if export_format == "xlsx":
            assert content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif export_format == "tsv":
            assert content_type == "text/tab-separated-values; charset=utf-8"
        elif export_format == "csv":
            assert content_type == "text/csv; charset=utf-8"
        elif export_format == "parquet":
            assert content_type == "application/vnd.apache.parquet"

    # Checks the response content depending on the headers values
    for header in [True, False]:
        for index in [True, False]:
            res = client.get(
                export_url,
                params={
                    **breakdown_params,
                    "metric_id": "CASHFLOW",
                    "export_format": "csv",
                    "header": header,
                    "index": index,
                },
            )
            assert res.status_code == 200, res.json()
            content = res.content
            df = pd.read_csv(io.BytesIO(content), sep=",", header=0 if header else None, index_col=0 if index else None)
            assert df.to_numpy().tolist() == [[686.0, 35.0], [319.0, 40.0], [5.0, 5.0]]
            if index:
                assert df.index.tolist() == ["2026-01-01 00:00:00", "2026-01-01 01:00:00", "2026-01-01 02:00:00"]


def test_output_gems_view_export(user_client: TestClient, internal_study_id: str, gems_views_output_dir: Path) -> None:
    client = user_client
    output_id = _import_output(client, internal_study_id, gems_views_output_dir)
    views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"
    export_url = f"{views_url}/view_area/export"
    per_scenario = {"time_granularity": "hour"}

    res = client.get(export_url, params=per_scenario)
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "GemsViewsNotMaterialized"
    task = wait_task_completion(client, None, client.post(f"{views_url}/materialize").json())
    assert task.status == TaskStatus.COMPLETED

    res = client.get(export_url, params=per_scenario)
    assert res.status_code == 200, res.json()
    rows = pl.read_parquet(io.BytesIO(download_to_bytes(client, res.json())))
    view_file = gems_views_output_dir / "views" / "output" / "view_area--hourly_per_scenario.parquet"
    assert_frame_equal(rows, pl.read_parquet(view_file).select(rows.columns))

    filters = {"metric_locations": "area1_node", "mc_years": "1", "metric_ids": "OV_COST, DTG_BY_TECHNOLOGY"}
    res = client.get(export_url, params={**per_scenario, **filters})
    assert res.status_code == 200, res.json()
    rows = pl.read_parquet(io.BytesIO(download_to_bytes(client, res.json())))
    assert rows.height == 9

    res = client.get(export_url, params={**per_scenario, "mc_years": "0"})
    assert res.status_code == 422, res.json()
    res = client.get(export_url, params={"time_granularity": "year", "statistics": True, "mc_years": "1"})
    assert res.status_code == 422, res.json()

    res = client.get(
        f"/v1/studies/{internal_study_id}/outputs/20201014-1427eco/gems-views/view_area/export", params=per_scenario
    )
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "OutputGemsViewsNotFound"

    res = client.post(f"/v1/studies/{internal_study_id}/outputs/{output_id}/_archive")
    assert res.status_code == 200, res.json()
    task = wait_task_completion(client, None, res.json())
    assert task.status == TaskStatus.COMPLETED
    res = client.get(export_url, params=per_scenario)
    assert res.status_code == 400, res.json()
    assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"

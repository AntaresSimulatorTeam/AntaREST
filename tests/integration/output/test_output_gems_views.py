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

import polars as pl
import pytest
from polars.testing import assert_frame_equal
from starlette.testclient import TestClient

from antarest.core.tasks.model import TaskStatus
from tests.integration.utils import wait_task_completion
from tests.test_helpers.download import download_to_bytes


def _zip_directory(directory: Path) -> io.BytesIO:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for path in directory.rglob("*"):
            if path.is_file():
                zf.write(path, path.relative_to(directory).as_posix())
    buffer.seek(0)
    return buffer


def test_output_gems_views(
    client: TestClient, user_access_token: str, internal_study_id: str, gems_views_output_dir: Path, tmp_path: Path
) -> None:
    client.headers = {"Authorization": f"Bearer {user_access_token}"}

    # Import an output containing GEMS views
    res = client.post(
        f"/v1/studies/{internal_study_id}/output", files={"output": _zip_directory(gems_views_output_dir)}
    )
    assert res.status_code == 202, res.json()
    output_id = res.json()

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
    task = wait_task_completion(client, user_access_token, task_id)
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
    task = wait_task_completion(client, user_access_token, res.json())
    assert task.status == TaskStatus.COMPLETED
    for res in (client.get(url), client.post(f"{url}/materialize")):
        assert res.status_code == 400, res.json()
        assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"


@pytest.mark.parametrize("output_storage", ["IN_STUDY_FILE_TREE", "OUT_OF_STUDY_FILE_TREE"])
def test_output_gems_view_matrix(
    client: TestClient,
    user_access_token: str,
    internal_study_id: str,
    gems_views_output_dir: Path,
    output_storage: str,
) -> None:
    client.headers = {"Authorization": f"Bearer {user_access_token}"}
    res = client.post(
        f"/v1/studies/{internal_study_id}/output",
        files={"output": _zip_directory(gems_views_output_dir)},
        params={"storage_type": output_storage},
    )
    assert res.status_code == 202, res.json()
    output_id = res.json()
    outputs = client.get(f"/v1/studies/{internal_study_id}/outputs").json()
    assert next(output for output in outputs if output["id"] == output_id)["storageType"] == output_storage
    views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"
    matrix_url = f"{views_url}/view_storage/matrix"
    synthesis = {"time_granularity": "year", "metric_location": "area3_node"}
    year_2 = {"time_granularity": "hour", "metric_location": "area3_node", "mc_year": 2}

    # The matrix needs the views to be materialized
    res = client.get(matrix_url, params=synthesis)
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "GemsViewsNotMaterialized"
    task = wait_task_completion(client, user_access_token, client.post(f"{views_url}/materialize").json())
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
    assert res.json()["description"] == (
        "Aggregation pattern with time granularity 'year' and scenario 'false' not found in view 'view_storage'"
    )

    # Location not in the view: only `area3_node` has a storage
    res = client.get(matrix_url, params={**synthesis, "metric_location": "area1_node"})
    assert res.status_code == 404, res.json()
    assert res.json()["description"] == "Location 'area1_node' not found in view 'view_storage'"

    # Legacy output
    res = client.get(
        f"/v1/studies/{internal_study_id}/outputs/20201014-1427eco/gems-views/view_storage/matrix", params=synthesis
    )
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "OutputGemsViewsNotFound"

    # Archived output
    res = client.post(f"/v1/studies/{internal_study_id}/outputs/{output_id}/_archive")
    assert res.status_code == 200, res.json()
    task = wait_task_completion(client, user_access_token, res.json())
    assert task.status == TaskStatus.COMPLETED
    res = client.get(matrix_url, params=synthesis)
    assert res.status_code == 400, res.json()
    assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"


def test_output_gems_view_export(
    client: TestClient, user_access_token: str, internal_study_id: str, gems_views_output_dir: Path
) -> None:
    client.headers = {"Authorization": f"Bearer {user_access_token}"}
    res = client.post(
        f"/v1/studies/{internal_study_id}/output", files={"output": _zip_directory(gems_views_output_dir)}
    )
    assert res.status_code == 202, res.json()
    output_id = res.json()
    views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views"
    export_url = f"{views_url}/view_area/export"
    per_scenario = {"time_granularity": "hour"}

    res = client.get(export_url, params=per_scenario)
    assert res.status_code == 404, res.json()
    assert res.json()["exception"] == "GemsViewsNotMaterialized"
    task = wait_task_completion(client, user_access_token, client.post(f"{views_url}/materialize").json())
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
    task = wait_task_completion(client, user_access_token, res.json())
    assert task.status == TaskStatus.COMPLETED
    res = client.get(export_url, params=per_scenario)
    assert res.status_code == 400, res.json()
    assert res.json()["exception"] == "UnsupportedOperationOnArchivedOutput"

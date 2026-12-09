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
from pathlib import Path

import pandas as pd
from starlette.testclient import TestClient

from antarest.core.tasks.model import TaskStatus
from tests.integration.output.test_output_gems_views import _zip_directory
from tests.integration.utils import wait_task_completion
from tests.test_helpers.download import download_to_bytes, wait_download_error


def _import_gems_output(client: TestClient, study_id: str, output_dir: Path) -> str:
    res = client.post(f"/v1/studies/{study_id}/output", files={"output": _zip_directory(output_dir)})
    assert res.status_code == 202, res.json()
    output_id: str = res.json()
    return output_id


def _aggregate(client: TestClient, study_id: str, output_id: str, kind: str, mc: str, **params: str) -> str:
    res = client.get(f"/v1/studies/{study_id}/{kind}/aggregate/{mc}/{output_id}", params=params)
    assert res.status_code == 200, res.json()
    download_id: str = res.json()
    return download_id


def test_aggregate_gems_output(
    client: TestClient, user_access_token: str, internal_study_id: str, gems_views_output_dir: Path
) -> None:
    client.headers = {"Authorization": f"Bearer {user_access_token}"}
    output_id = _import_gems_output(client, internal_study_id, gems_views_output_dir)
    values = {"query_file": "values", "frequency": "hourly"}

    download_id = _aggregate(client, internal_study_id, output_id, "areas", "mc-ind", **values)
    res = wait_download_error(client, download_id)
    assert res.status_code == 422
    assert "not materialized" in res.json()["description"]

    views_url = f"/v1/studies/{internal_study_id}/outputs/{output_id}/gems-views/materialize"
    task = wait_task_completion(client, user_access_token, client.post(views_url).json())
    assert task.status == TaskStatus.COMPLETED

    download_id = _aggregate(
        client,
        internal_study_id,
        output_id,
        "areas",
        "mc-ind",
        **values,
        areas_ids="AREA1_NODE",
        columns_names="ov_cost,dtg_by_technology",
        format="parquet",
    )
    df = pd.read_parquet(io.BytesIO(download_to_bytes(client, download_id)))
    assert list(df.columns) == [
        "area",
        "mcYear",
        "timeId",
        "OV_COST",
        "gas / DTG_BY_TECHNOLOGY",
        "nuclear / DTG_BY_TECHNOLOGY",
    ]
    assert df.iloc[0].tolist() == ["area1_node", 1, 1, 3950350.0, 324.0, 2930.0]

    download_id = _aggregate(
        client,
        internal_study_id,
        output_id,
        "areas",
        "mc-all",
        query_file="values",
        frequency="annual",
        areas_ids="area1_node",
        columns_names="OV_COST",
    )
    df = pd.read_csv(io.BytesIO(download_to_bytes(client, download_id)))
    assert list(df.columns) == ["area", "timeId", "OV_COST EXP", "OV_COST STD", "OV_COST MIN", "OV_COST MAX"]
    assert df.iloc[0].tolist() == ["area1_node", 1, 3649555811.5, 995431972.5, 2654123839.0, 4644987784.0]

    download_id = _aggregate(
        client, internal_study_id, output_id, "links", "mc-ind", **values, links_ids="area1_area2_link", mc_years="1"
    )
    df = pd.read_csv(io.BytesIO(download_to_bytes(client, download_id)))
    assert df["link"].unique().tolist() == ["area1_area2_link"]
    assert df["FLOW_LIN"].tolist() == [-200.0, -200.0, -200.0]

    download_id = _aggregate(
        client, internal_study_id, output_id, "areas", "mc-ind", query_file="details", frequency="hourly"
    )
    df = pd.read_csv(io.BytesIO(download_to_bytes(client, download_id)))
    assert list(df.columns[:4]) == ["area", "cluster", "mcYear", "timeId"]
    assert "area1_thermal_gas" in df["cluster"].tolist()

    download_id = _aggregate(
        client, internal_study_id, output_id, "areas", "mc-ind", query_file="values", frequency="daily"
    )
    res = wait_download_error(client, download_id)
    assert res.status_code == 422
    assert "no aggregation pattern 'day per scenario'" in res.json()["description"]

    download_id = _aggregate(
        client, internal_study_id, output_id, "areas", "mc-ind", query_file="details-res", frequency="hourly"
    )
    res = wait_download_error(client, download_id)
    assert res.status_code == 422
    assert "view 'view_renewable' not found in the output" in res.json()["description"]

    res = client.get(
        f"/v1/studies/{internal_study_id}/outputs/{output_id}/aggregate/areas/mc-ind",
        params={**values, "columns_names": "fake_col"},
    )
    assert res.status_code == 200, res.json()
    df = pd.read_csv(io.BytesIO(download_to_bytes(client, res.json())))
    assert list(df.columns) == ["area", "mcYear", "timeId"]

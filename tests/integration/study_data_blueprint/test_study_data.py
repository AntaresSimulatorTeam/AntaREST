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

import pytest
from httpx import Headers
from starlette.testclient import TestClient

from antarest.core.serde.json import from_json
from antarest.core.tasks.model import TaskStatus
from tests.integration.studies_blueprint.utils import create_minimal_study
from tests.integration.study_data_blueprint import ASSETS_DIR
from tests.integration.utils import wait_task_completion
from tests.test_helpers.download import download_to_bytes

GEMS_ASSETS_DIR = Path(__file__).parents[2] / "study" / "dao" / "assets" / "gems"

# Maps each GEMS asset to its location inside a study
GEMS_STUDY_FILES = {
    "libraries/8_1_simulator_nr_tests.yml": "input/model-libraries/library.yml",
    "taxonomy/taxonomy.yml": "input/taxonomy.yml",
    "system/system.yml": "input/system.yml",
    "catalogs/antares_legacy_area_catalog.yml": "input/catalogs/antares_legacy_area_catalog.yml",
    "data-series/max_load_values.tsv": "input/data-series/max_load_values.tsv",
    "data-series/time-and-scenario-dependent-example.csv": "input/data-series/time-and-scenario-dependent-example.csv",
}


def test_study_data(client: TestClient, user_access_token: str, internal_study_id: str) -> None:
    client.headers = Headers({"Authorization": f"Bearer {user_access_token}"})

    # Upgrades the study in v10.2
    res = client.put(f"/v1/studies/{internal_study_id}/upgrade", params={"target_version": "10.2"})
    task_id = res.json()
    task = wait_task_completion(client, user_access_token, task_id, base_timeout=20)
    assert task.status == TaskStatus.COMPLETED

    # Add a binding constraint
    body: dict[str, object] | list[dict[str, object]] = {
        "name": "Constraint1",
        "terms": [{"weight": 4, "data": {"area1": "de", "area2": "es"}}],
    }
    res = client.post(f"/v1/studies/{internal_study_id}/bindingconstraints", json=body)
    res.raise_for_status()

    # Change the enr-modeling to be able to create a renewable cluster
    body = {"renewableGenerationModelling": "clusters"}
    res = client.put(f"/v1/studies/{internal_study_id}/config/advancedparameters/form", json=body)
    res.raise_for_status()

    # Add a renewable inside area `fr`
    body = {
        "name": "solar cluster",
        "group": "Solar PV",
        "nominalCapacity": 5001,
        "unitCount": 1,
        "tsInterpretation": "production-factor",
        "enabled": True,
    }
    res = client.post(f"/v1/studies/{internal_study_id}/areas/fr/clusters/renewable", json=body)
    res.raise_for_status()

    # Add a short-term storage inside area `es`
    body = {"name": "my_battery", "group": "Battery"}
    res = client.post(f"/v1/studies/{internal_study_id}/areas/es/storages", json=body)
    res.raise_for_status()

    # Add a constraint inside the created sts
    body = [{"name": "C1?", "occurrences": [{"hours": [2, 3]}, {"hours": [148]}]}]
    res = client.post(f"/v1/studies/{internal_study_id}/areas/es/storages/my_battery/additional-constraints", json=body)
    res.raise_for_status()

    # Add 2 reserve definitions
    body = {"name": "r1", "type": "down"}
    res = client.post(f"/v1/studies/{internal_study_id}/areas/fr/reserves", json=body)
    res.raise_for_status()

    body = {"name": "r2", "type": "up"}
    res = client.post(f"/v1/studies/{internal_study_id}/areas/fr/reserves", json=body)
    res.raise_for_status()

    # Add a thermal cluster with 2 reserve certifications and a symmetry
    body = {"name": "my_thermal"}
    res = client.post(f"/v1/studies/{internal_study_id}/areas/fr/clusters/thermal", json=body)
    res.raise_for_status()

    body = {"r1": {"my_thermal": {}}, "r2": {"my_thermal": {}}}
    res = client.put(f"/v1/studies/{internal_study_id}/areas/fr/reserves/certifications/thermals", json=body)
    res.raise_for_status()

    body = {"my_thermal": [["r1", "r2"]]}
    res = client.put(f"/v1/studies/{internal_study_id}/areas/fr/reserves/symmetries/thermals", json=body)
    res.raise_for_status()

    # Check the `/data` endpoint response
    expected_result_path = ASSETS_DIR / "study_data.json"
    expected_json = from_json(expected_result_path.read_text())

    res = client.get(f"/v1/studies/{internal_study_id}/data")
    actual_json = res.json()

    # Sort the filters for areas to ensure test reproducibility
    for content in [actual_json, expected_json]:
        for area in content["areas"]:
            for key in ["filterByYear", "filterSynthesis"]:
                area["properties"][key] = sorted(area["properties"][key])

    assert actual_json == expected_json


@pytest.mark.parametrize("version", ["8.8", "9.2", "9.3", "10.2"])
def test_minimal_case_with_other_versions(client: TestClient, user_access_token: str, version: str) -> None:
    """
    Ensures the `/data` endpoint does not raise for minimal studies in all versions handled by antares-craft
    """
    client.headers = Headers({"Authorization": f"Bearer {user_access_token}"})

    # Creates a minimal study in the given version
    res = client.post("/v1/studies", params={"name": "MyStudy", "version": version, "storage_mode": "database"})
    res.raise_for_status()
    study_id = res.json()
    create_minimal_study(client, study_id)

    # Ensures the endpoint does not crash
    res = client.get(f"/v1/studies/{study_id}/data")
    res.raise_for_status()
    assert res.json()["metadata"] == {"name": "MyStudy", "version": version}
    # No GEMS library means no GEMS block
    assert "gems" not in res.json()


def _import_gems_study(client: TestClient, storage_mode: str) -> str:
    """
    Imports a v10.2 study holding GEMS input files, along with the legacy objects they refer to.
    """
    res = client.post("/v1/studies", params={"name": "GemsStudy", "version": "10.2"})
    res.raise_for_status()
    study_id = res.json()
    for area in ["west", "West-H2"]:
        client.post(f"/v1/studies/{study_id}/areas", json={"name": area, "type": "AREA"}).raise_for_status()
    res = client.post(f"/v1/studies/{study_id}/areas/west/clusters/thermal", json={"name": "gas_cluster"})
    res.raise_for_status()

    res = client.get(f"/v1/studies/{study_id}/export")
    res.raise_for_status()
    buffer = io.BytesIO(download_to_bytes(client, res.json()["file"]["id"]))

    with zipfile.ZipFile(buffer, "a") as zf:
        # The export may nest the study inside a root folder
        root = next(name for name in zf.namelist() if name.endswith("study.antares")).removesuffix("study.antares")
        for asset, target in GEMS_STUDY_FILES.items():
            zf.write(GEMS_ASSETS_DIR / asset, root + target)
        # The optim config assets refer to models missing from the library above
        zf.writestr(
            root + "input/optim-config.yml", "resolution:\n  mode: sequential-subproblems\n  block-length: 168\n"
        )
        # The system file refers to the scenario group `sg1`
        zf.writestr(root + "input/data-series/modeler-scenariobuilder.dat", "sg1, 0 = 1\n")

    res = client.post("/v1/studies/_import", params={"storage_mode": storage_mode}, files={"study": buffer.getvalue()})
    assert res.status_code == 201, res.json()
    return str(res.json())


@pytest.mark.parametrize("storage_mode", ["database", "filesystem"])
def test_study_data_gems(client: TestClient, user_access_token: str, storage_mode: str) -> None:
    client.headers = Headers({"Authorization": f"Bearer {user_access_token}"})
    study_id = _import_gems_study(client, storage_mode)

    res = client.get(f"/v1/studies/{study_id}/data")
    res.raise_for_status()
    body = res.json()

    # GEMS data can only be read for database studies
    if storage_mode == "filesystem":
        assert "gems" not in body
        return

    gems = body["gems"]
    assert gems.keys() == {"libraries", "system", "taxonomy", "catalogs", "optimConfig"}

    [library] = gems["libraries"]
    assert library["id"] == "andromede-v1-models-weo-hybrid"
    assert "portTypes" in library
    assert gems["taxonomy"]["id"] == "antares_legacy_taxonomy"
    assert [catalog["id"] for catalog in gems["catalogs"]] == ["antares_area_metrics"]
    assert gems["optimConfig"]["resolution"]["blockLength"] == 168

    system = gems["system"]
    assert {component["id"] for component in system["components"]} == {"dsr", "electrolyser", "electrolyser2"}
    assert system["thermalCapacityConnections"] == [
        {
            "component": "electrolyser",
            "port": "power_port",
            "thermalComponent": {"area": "west", "clusterId": "gas_cluster"},
        }
    ]

    # Constants are returned as is, while series are referenced by their matrix id
    dsr = next(component for component in system["components"] if component["id"] == "dsr")
    parameters = {parameter["id"]: parameter for parameter in dsr["parameters"]}
    assert parameters["curtailment_price"]["value"] == 10
    assert parameters["curtailment_price"]["timeDependent"] is False
    res = client.get(f"/v1/matrix/{parameters['max_load']['value']}")
    res.raise_for_status()
    assert res.json()["data"]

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

from starlette.testclient import TestClient

from antarest.core.jwt import DEFAULT_ADMIN_USER
from antarest.core.model import StudyPermissionType
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.login.utils import current_user_context
from antarest.study.service import StudyService
from tests.study.dao.conftest import add_library_file_to_study_dao


def test_get_model(study_service: StudyService, admin_client: TestClient) -> None:
    client = admin_client
    study_id = client.post(
        "/v1/studies", params={"name": "test_study", "version": "10.2", "storage_mode": "filesystem"}
    ).json()
    base_url = f"/v1/studies/{study_id}/libraries"

    # No library yet
    res = client.get(f"{base_url}/andromede-v1-models-weo-hybrid/models/dsr")
    assert res.status_code == 404

    with db(), current_user_context(DEFAULT_ADMIN_USER):
        study = study_service.check_study_access(study_id, StudyPermissionType.WRITE)
        dao = study_service.get_study_interface(study)._get_dao()  # type: ignore[attr-defined]
        add_library_file_to_study_dao(dao)

    res = client.get(f"{base_url}/andromede-v1-models-weo-hybrid/models/dsr")
    assert res.status_code == 200
    model = res.json()
    assert model["id"] == "dsr"
    assert model["parameters"]
    assert model["variables"]

    # Unknown model / library
    res = client.get(f"{base_url}/andromede-v1-models-weo-hybrid/models/unknown")
    assert res.status_code == 404
    res = client.get(f"{base_url}/unknown/models/dsr")
    assert res.status_code == 404


def test_create_and_edit_model(study_service: StudyService, admin_client: TestClient) -> None:
    client = admin_client
    study_id = client.post(
        "/v1/studies", params={"name": "test_study", "version": "10.2", "storage_mode": "filesystem"}
    ).json()
    base_url = f"/v1/studies/{study_id}/libraries/andromede-v1-models-weo-hybrid/models"
    new_model = {"id": "my_model", "taxonomy-category": "default", "parameters": [{"id": "p1"}]}

    # No library yet
    assert client.post(base_url, json=new_model).status_code == 404
    assert client.put(f"{base_url}", json=new_model).status_code == 404

    with db(), current_user_context(DEFAULT_ADMIN_USER):
        study = study_service.check_study_access(study_id, StudyPermissionType.WRITE)
        dao = study_service.get_study_interface(study)._get_dao()  # type: ignore[attr-defined]
        add_library_file_to_study_dao(dao)

    category = client.get(f"{base_url}/dsr").json()["taxonomy-category"]
    new_model["taxonomy-category"] = category

    # Creation
    res = client.post(base_url, json=new_model)
    assert res.status_code == 200, res.json()
    assert res.json()["id"] == "my_model"
    assert [p["id"] for p in client.get(f"{base_url}/my_model").json()["parameters"]] == ["p1"]

    # Creating it twice fails, and so does an invalid payload
    assert client.post(base_url, json=new_model).status_code == 409
    assert client.post(base_url, json={"id": "other"}).status_code == 422

    # Edition
    edited = {**new_model, "description": "edited", "parameters": [{"id": "p2"}]}
    res = client.put(f"{base_url}", json=edited)
    assert res.status_code == 200, res.json()
    got = client.get(f"{base_url}/my_model").json()
    assert got["description"] == "edited"
    assert [p["id"] for p in got["parameters"]] == ["p2"]
    # Other models are untouched
    assert client.get(f"{base_url}/dsr").status_code == 200

    # Edition errors
    assert client.put(f"{base_url}", json={**edited, "id": "unknown"}).status_code == 404
    res = client.put(f"/v1/studies/{study_id}/libraries/unknown/models/", json=edited)
    assert res.status_code == 404

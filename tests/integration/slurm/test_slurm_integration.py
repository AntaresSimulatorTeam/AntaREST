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

import time
from typing import Any

import pytest
from starlette.testclient import TestClient

from tests.integration.conftest import RUN_ON_WINDOWS

pytestmark = pytest.mark.skipif(RUN_ON_WINDOWS, reason="Docker fails on Windows")

JOB_POLL_TIMEOUT_SECONDS = 120.0
JOB_POLL_INTERVAL_SECONDS = 0.5


def _wait_for_job(client: TestClient, job_id: str, timeout: float = JOB_POLL_TIMEOUT_SECONDS) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last_job: dict[str, Any] | None = None
    while time.monotonic() < deadline:
        res = client.get(f"/v1/launcher/jobs/{job_id}")
        assert res.status_code == 200, res.text
        job: dict[str, Any] = res.json()
        last_job = job
        if job["status"] in ("success", "failed"):
            return job
        time.sleep(JOB_POLL_INTERVAL_SECONDS)
    raise TimeoutError(f"Job {job_id} did not finish within {timeout}s (last state: {last_job})")


def test_slurm_load(admin_client: TestClient) -> None:
    res = admin_client.get("/v1/launcher/load", params={"launcher_id": "slurm_id"})
    assert res.status_code == 200, res.text

    payload = res.json()
    assert payload["launcherStatus"] == "SUCCESS"
    assert payload["allocatedCpuRate"] == 0.0
    assert payload["nbQueuedJobs"] == 0
    assert 0.0 <= payload["clusterLoadRate"] <= 100.0


def test_slurm_run_study_end_to_end(admin_client: TestClient) -> None:
    res = admin_client.post("/v1/studies", params={"name": "slurm-e2e", "version": "9.3"})
    assert res.status_code == 201, res.text
    study_id: str = res.json()

    res = admin_client.post(f"/v1/studies/{study_id}/areas", json={"name": "fr", "type": "AREA"})
    assert res.status_code == 200, res.text

    res = admin_client.put(
        f"/v1/studies/{study_id}/config/general/form",
        json={"firstDay": 1, "lastDay": 7, "nbYears": 1},
    )
    assert res.status_code == 200, res.text

    res = admin_client.post(
        f"/v1/launcher/run/{study_id}",
        params={"launcher": "slurm_id", "version": "9.3"},
        json={"nb_cpu": 1},
    )
    assert res.status_code == 200, res.text
    job_id: str = res.json()["job_id"]

    job = _wait_for_job(admin_client, job_id)
    logs_res = admin_client.get(f"/v1/launcher/jobs/{job_id}/logs")
    assert logs_res.status_code == 200, logs_res.text
    logs: str | None = logs_res.json()

    assert job["status"] == "success", f"Expected success, got {job!r}\nLogs:\n{logs}"
    output_id: str | None = job["output_id"]
    assert output_id is not None and output_id != ""

    assert logs is not None
    assert "Antares Solver v9.3" in logs

    outputs_res = admin_client.get(f"/v1/studies/{study_id}/outputs")
    assert outputs_res.status_code == 200, outputs_res.text
    output_ids = [output["id"] for output in outputs_res.json()]
    assert output_id in output_ids


def test_slurm_job_failure_reported(admin_client: TestClient) -> None:
    res = admin_client.post("/v1/studies", params={"name": "slurm-fail", "version": "9.3"})
    assert res.status_code == 201, res.text
    study_id: str = res.json()

    res = admin_client.post(
        f"/v1/launcher/run/{study_id}",
        params={"launcher": "slurm_id", "version": "9.3"},
        json={"nb_cpu": 1},
    )
    assert res.status_code == 200, res.text
    job_id: str = res.json()["job_id"]

    job = _wait_for_job(admin_client, job_id)
    assert job["status"] == "failed", f"Expected failed, got {job!r}"

    err_logs_res = admin_client.get(f"/v1/launcher/jobs/{job_id}/logs", params={"log_type": "STDERR"})
    assert err_logs_res.status_code == 200, err_logs_res.text
    err_logs: str | None = err_logs_res.json()
    assert err_logs is not None
    assert "No area found" in err_logs

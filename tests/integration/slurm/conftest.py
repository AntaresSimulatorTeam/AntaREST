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

import os
import time
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import paramiko
import pytest
from antares.study.version import SolverVersion
from fastapi import FastAPI
from testcontainers.core.container import DockerContainer
from testcontainers.core.image import DockerImage

from antarest.core.config import Config, NbCoresConfig, SlurmConfig, TimeLimitConfig
from antarest.core.jwt import DEFAULT_ADMIN_USER
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.launcher.adapters.slurm_launcher.slurm_launcher import SlurmLauncher
from antarest.launcher.ssh_client import SlurmError, calculates_slurm_load, execute_command
from antarest.launcher.ssh_config import SSHConfigDTO
from antarest.main import init_db, inject_services
from antarest.service_creator import Services
from antarest.study.repository import AccessPermissions, StudyFilter
from tests.integration.assets import ASSETS_DIR
from tests.integration.conftest import RESOURCES_DIR, _render_config
from tests.integration.utils import wait_for

SLURM_DOCKER_DIR = Path(__file__).parent.resolve()
SLURM_IMAGE_TAG = "antarest-slurm-test:9.3.13"
SLURM_USERNAME = "slurmtest"
SLURM_PARTITION = "debug"
SLURM_SCRIPT_PATH = "/opt/antares/launch_antares.sh"
SLURM_READY_TIMEOUT_SECONDS = 60.0

_PROXY_ENV_KEYS = ("http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "no_proxy", "NO_PROXY")


@dataclass(frozen=True)
class SlurmClusterInfo:
    host: str
    port: int
    username: str
    private_key_file: Path
    partition: str
    slurm_script_path: str
    antares_versions: tuple[SolverVersion, ...]

    def to_slurm_config(self, local_workspace: Path, launcher_id: str = "slurm_id") -> SlurmConfig:
        return SlurmConfig(
            id=launcher_id,
            name="slurm",
            local_workspace=local_workspace,
            username=self.username,
            hostname=self.host,
            port=self.port,
            private_key_file=self.private_key_file,
            default_wait_time=1,
            time_limit=TimeLimitConfig(min=1, default=1, max=24),
            nb_cores=NbCoresConfig(min=1, default=1, max=4),
            default_json_db_name="antares_launcher_db.json",
            slurm_script_path=self.slurm_script_path,
            partition=self.partition,
            antares_versions_on_remote_server=list(self.antares_versions),
        )


def _proxy_build_kwargs() -> dict[str, Any]:
    buildargs = {key: value for key in _PROXY_ENV_KEYS if (value := os.environ.get(key))}
    if not buildargs:
        return {}
    return {"buildargs": buildargs, "network_mode": "host"}


def _wait_for_slurm_ready(
    container: DockerContainer,
    ssh_config: SSHConfigDTO,
    partition: str,
    timeout: float = SLURM_READY_TIMEOUT_SECONDS,
) -> None:
    deadline = time.monotonic() + timeout
    last_error: Exception | None = None
    while time.monotonic() < deadline:
        try:
            calculates_slurm_load(ssh_config, partition)
            node_state = execute_command(ssh_config, ["sinfo", f"--partition={partition}", "-h", "-o", "%T"])
            if node_state.strip() == "idle":
                return
            last_error = SlurmError(f"SLURM node not idle yet: {node_state!r}")
        except Exception as exc:
            last_error = exc
        time.sleep(0.5)

    stdout, stderr = container.get_logs()
    raise TimeoutError(
        f"SLURM container was not ready after {timeout}s (last error: {last_error}).\n"
        f"--- container stdout ---\n{stdout.decode('utf-8', errors='replace')}\n"
        f"--- container stderr ---\n{stderr.decode('utf-8', errors='replace')}"
    )


@pytest.fixture(scope="session")
def slurm_cluster(tmp_path_factory: pytest.TempPathFactory) -> Iterator[SlurmClusterInfo]:
    ssh_dir = tmp_path_factory.mktemp("slurm_ssh")
    private_key_file = ssh_dir / "id_rsa"
    key = paramiko.RSAKey.generate(2048)
    key.write_private_key_file(str(private_key_file))
    private_key_file.chmod(0o600)
    public_key = f"{key.get_name()} {key.get_base64()}"

    with DockerImage(
        path=SLURM_DOCKER_DIR,
        tag=SLURM_IMAGE_TAG,
        clean_up=False,
        **_proxy_build_kwargs(),
    ) as image:
        with DockerContainer(
            image=str(image),
            env={"SSH_AUTHORIZED_KEY": public_key},
            ports=[22],
        ) as container:
            host = container.get_container_host_ip()
            port = int(container.get_exposed_port(22))
            ssh_config = SSHConfigDTO(
                config_path=Path(),
                username=SLURM_USERNAME,
                hostname=host,
                port=port,
                private_key_file=private_key_file,
            )
            _wait_for_slurm_ready(container, ssh_config, SLURM_PARTITION)

            yield SlurmClusterInfo(
                host=host,
                port=port,
                username=SLURM_USERNAME,
                private_key_file=private_key_file,
                partition=SLURM_PARTITION,
                slurm_script_path=SLURM_SCRIPT_PATH,
                antares_versions=(SolverVersion.parse("9.3"),),
            )


@pytest.fixture
def app_and_services(
    base_app: FastAPI,
    tmp_path: Path,
    db_path: Path,
    slurm_cluster: SlurmClusterInfo,
) -> Iterable[tuple[FastAPI, Services]]:
    app = base_app
    db_url = f"sqlite:///{db_path}"

    ext_workspace_path = tmp_path / "ext_workspace"
    ext_workspace_path.mkdir(exist_ok=True)
    sta_mini_zip_path = ASSETS_DIR.joinpath("STA-mini.zip")
    with zipfile.ZipFile(sta_mini_zip_path) as zip_output:
        zip_output.extractall(path=ext_workspace_path)

    config_path = tmp_path / "config.yml"
    _render_config(config_path, db_url, tmp_path)
    config = Config.from_yaml_file(res=RESOURCES_DIR, file=config_path)

    slurm_workspace = tmp_path / "slurm_workspace"
    slurm_workspace.mkdir(exist_ok=True)
    existing_configs = list(config.launcher.configs or [])
    config = config.model_copy(
        update={
            "launcher": config.launcher.model_copy(
                update={"configs": [*existing_configs, slurm_cluster.to_slurm_config(slurm_workspace)]},
            )
        }
    )

    init_db(config, config_path, auto_upgrade=False, init_admin=False)
    services = inject_services(app, config)

    services.watcher.start()

    def is_study_scanned() -> bool:
        with db():
            studies = services.study.get_studies_information(
                StudyFilter(access_permissions=AccessPermissions.for_user(DEFAULT_ADMIN_USER))
            )
            return len(studies) == 1

    wait_for(is_study_scanned, timeout=10, sleep_time=0.01)

    try:
        yield app, services
    finally:
        if services.launcher is not None:
            for launcher in services.launcher.launchers.values():
                if isinstance(launcher, SlurmLauncher):
                    thread = launcher.thread
                    launcher.stop()
                    if thread is not None:
                        thread.join(timeout=10)
        services.watcher.stop()

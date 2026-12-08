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

"""Start a throwaway AntaREST backend with a fresh data dir for Playwright E2E tests."""

import os
import shutil
import zipfile
from pathlib import Path

import uvicorn
import yaml

from antarest.main import LOGGING_CONFIG, fastapi_app

ROOT_DIR = Path(__file__).resolve().parents[1]


def write_config(data_dir: Path, admin_pwd: str, jwt_key: str) -> Path:
    config = {
        "security": {"disabled": False, "jwt_key": jwt_key, "admin_pwd": admin_pwd},
        "db": {"url": f"sqlite:///{data_dir / 'database.db'}", "pool_use_null": True},
        "storage": {
            "tmp_dir": str(data_dir / "tmp"),
            "matrixstore": str(data_dir / "matrices"),
            "matrixstore_format": "feather",
            "archive_dir": str(data_dir / "archives"),
            "workspaces": {
                "default": {"path": str(data_dir / "internal")},
                "studies": {"path": str(data_dir / "studies")},
            },
        },
        "launcher": {
            "default": "local",
            "launchers": [
                {
                    "id": "local",
                    "name": "my_local",
                    "type": "local",
                    "binaries": {700: "path/to/700"},
                    "enable_nb_cores_detection": True,
                }
            ],
        },
        "server": {"worker_threadpool_size": 12, "services": ["watcher"]},
        "logging": {"level": "INFO", "logfile": str(data_dir / "antarest.log")},
        "debug": False,
    }
    config_path = data_dir / "application.yaml"
    config_path.write_text(yaml.safe_dump(config))
    return config_path


def main() -> None:
    port = int(os.environ.get("E2E_BACKEND_PORT", "18080"))
    data_dir = Path(os.environ.get("E2E_DATA_DIR", "/tmp/antares-e2e")).resolve()
    admin_pwd = os.environ.get("E2E_ADMIN_PWD", "admin-e2e-password")
    jwt_key = os.environ.get("E2E_JWT_KEY", "e2e-jwt-secret-key-at-least-32-bytes")

    shutil.rmtree(data_dir, ignore_errors=True)
    for name in ("studies", "internal", "tmp", "matrices", "archives"):
        (data_dir / name).mkdir(parents=True)
    with zipfile.ZipFile(ROOT_DIR / "examples/studies/STA-mini.zip") as archive:
        archive.extractall(data_dir / "studies")

    app = fastapi_app(write_config(data_dir, admin_pwd, jwt_key), mount_front=False, auto_upgrade_db=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_config=LOGGING_CONFIG)


if __name__ == "__main__":
    main()

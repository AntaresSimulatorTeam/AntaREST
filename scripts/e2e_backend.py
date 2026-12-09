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

import json
import os
import shutil
import threading
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import uvicorn
import yaml

from antarest.main import LOGGING_CONFIG, fastapi_app

ROOT_DIR = Path(__file__).resolve().parents[1]
SOLVER_STUB = ROOT_DIR / "scripts/e2e_solver_stub.py"

LDAP_USERNAME = "ldap-user"
LDAP_PASSWORD = "ldap-e2e-password"
LDAP_MAPPED_EXT_GROUP = "ext-e2e-group"
LDAP_MAPPED_GROUP_ID = "e2e-ldap-group"
LDAP_MAPPED_GROUP_NAME = "E2E LDAP Group"
LDAP_UNMAPPED_EXT_GROUP = "ext-unmapped-group"
LDAP_UNMAPPED_GROUP_NAME = "Unmapped External Group"


class LdapStubHandler(BaseHTTPRequestHandler):
    """Answers `POST /auth` like the external auth service `LdapService._fetch` calls."""

    def do_POST(self) -> None:
        if self.path != "/auth":
            self._send_json(404, {"detail": "Not found"})
            return
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if body.get("user") == LDAP_USERNAME and body.get("password") == LDAP_PASSWORD:
            groups = {LDAP_MAPPED_EXT_GROUP: LDAP_MAPPED_GROUP_NAME, LDAP_UNMAPPED_EXT_GROUP: LDAP_UNMAPPED_GROUP_NAME}
            self._send_json(200, {"firstName": "Ldap", "lastName": "User", "groups": groups})
        else:
            self._send_json(401, {"detail": "Invalid credentials"})

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        pass


def start_ldap_stub() -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", 0), LdapStubHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def write_config(data_dir: Path, admin_pwd: str, jwt_key: str, ldap_url: str) -> Path:
    config = {
        "security": {
            "disabled": False,
            "jwt_key": jwt_key,
            "admin_pwd": admin_pwd,
            "external_auth": {
                "url": ldap_url,
                "add_ext_groups": False,
                "group_mapping": {LDAP_MAPPED_EXT_GROUP: LDAP_MAPPED_GROUP_ID},
                "default_group_role": 10,
            },
        },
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
                    "binaries": {700: str(SOLVER_STUB), 930: str(SOLVER_STUB)},
                    "local_workspace": str(data_dir / "local_workspace"),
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
    for name in ("studies", "internal", "tmp", "matrices", "archives", "local_workspace"):
        (data_dir / name).mkdir(parents=True)
    with zipfile.ZipFile(ROOT_DIR / "examples/studies/STA-mini.zip") as archive:
        archive.extractall(data_dir / "studies")

    ldap_server = start_ldap_stub()
    try:
        ldap_url = f"http://127.0.0.1:{ldap_server.server_address[1]}"
        config_path = write_config(data_dir, admin_pwd, jwt_key, ldap_url)
        app = fastapi_app(config_path, mount_front=False, auto_upgrade_db=True)
        uvicorn.run(app, host="127.0.0.1", port=port, log_config=LOGGING_CONFIG)
    finally:
        ldap_server.shutdown()
        ldap_server.server_close()


if __name__ == "__main__":
    main()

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
from pathlib import Path

from antarest.core.config import Config
from antarest.core.interfaces.service import IService
from antarest.core.logging.utils import configure_logger
from antarest.core.utils.fastapi_sqlalchemy.middleware import init_db_singleton
from antarest.core.utils.utils import get_local_path
from antarest.service_creator import (
    SESSION_ARGS,
    Module,
    create_archive_worker,
    create_blob_gc,
    create_core_services,
    create_matrix_gc,
    create_variable_view_gc,
    create_watcher,
    init_db_engine,
)
from antarest.study.storage.auto_archive_service import AutoArchiveService


def _init(config_file: Path, services_list: list[Module]) -> list[IService]:
    res = get_local_path() / "resources"
    config = Config.from_yaml_file(res=res, file=config_file)
    engine = init_db_engine(config, False, config_file)
    init_db_singleton(custom_engine=engine, session_args=SESSION_ARGS)
    configure_logger(config)

    core_services = create_core_services(config)

    services: list[IService] = []

    if Module.WATCHER in services_list:
        watcher = create_watcher(config=config, study_service=core_services.study_service)
        services.append(watcher)

    if Module.MATRIX_GC in services_list:
        matrix_gc = create_matrix_gc(config, core_services.matrix_service)
        services.append(matrix_gc)

    if Module.BLOB_GC in services_list:
        blob_gc = create_blob_gc(config, core_services.blob_service)
        services.append(blob_gc)

    if Module.VARIABLE_VIEW_GC in services_list:
        variable_view_gc = create_variable_view_gc(config)
        services.append(variable_view_gc)

    if Module.AUTO_ARCHIVER in services_list:
        auto_archive_service = AutoArchiveService(
            core_services.study_archive_service, core_services.output_service, config
        )
        services.append(auto_archive_service)

    if Module.ARCHIVE_WORKER in services_list:
        worker = create_archive_worker(config, "test", event_bus=core_services.event_bus)
        services.append(worker)

    return services


def start_all_services(config_file: Path, services_list: list[Module]) -> None:
    """
    Start all services in a worker.

    This function is used to start all services in a worker.
    Each worker is started in a different docker image.

    Args:
        config_file: Path to the configuration file (`application.yaml`)
        services_list: List of services to start.
    """
    services = _init(config_file, services_list)
    for service in services:
        service.start(threaded=True)
    # Once started, the worker must wait indefinitely (demon service).
    # This loop may be interrupted using Crl+C
    while True:
        time.sleep(2)

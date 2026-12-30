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

"""Fixtures for maintenance integration tests."""

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine.base import Engine

from antarest.blobstore.repository import BlobContentRepository
from antarest.blobstore.service import BlobService
from antarest.core.config import Config, RedisConfig
from antarest.core.interfaces.eventbus import IEventBus
from antarest.core.tasks.repository import TaskJobRepository
from antarest.core.tasks.service import ITaskService, TaskJobService
from antarest.eventbus.main import build_eventbus
from antarest.service_creator import new_redis_instance
from tests.conftest_db import db_middleware_fixture
from tests.integration.backends import TestResources
from tests.matrixstore.conftest import (
    content_repo_fixture,
    dataset_repo_fixture,
    matrix_repo_fixture,
    matrix_service_fixture,
)

db_middleware = db_middleware_fixture
matrix_repo = matrix_repo_fixture
dataset_repo = dataset_repo_fixture
content_repo = content_repo_fixture
matrix_service = matrix_service_fixture


@pytest.fixture(name="db_engine")
def db_engine_fixture(test_resources: TestResources) -> Iterator[Engine]:
    """
    Create a SQLAlchemy engine pointing to the per-test integration database.
    """
    connect_args: dict[str, Any] = {}
    if test_resources.db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    engine = create_engine(test_resources.db_url, connect_args=connect_args)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(name="simple_blob_service")
def simple_blob_service_fixture(tmp_path: Path) -> BlobService:
    """
    Function-scoped BlobService fixture for isolation between tests.

    Each test gets a fresh BlobService with an empty blob store.
    """
    blob_dir = tmp_path / "blob_store"
    blob_dir.mkdir()
    blob_content_repository = BlobContentRepository(bucket_dir=blob_dir)
    return BlobService(blob_content_repository=blob_content_repository)


@pytest.fixture(name="event_bus")
def event_bus_fixture(test_resources: TestResources) -> Iterator[IEventBus]:
    """
    Function-scoped EventBus backed by Redis when testcontainers are enabled,
    or LocalEventBus otherwise.
    """
    redis_client = (
        new_redis_instance(RedisConfig(host=test_resources.redis.host, port=test_resources.redis.port))
        if test_resources.redis is not None
        else None
    )
    event_bus = build_eventbus(autostart=True, redis_client=redis_client)
    try:
        yield event_bus
    finally:
        event_bus.stop()


@pytest.fixture
def task_service(task_job_repository: TaskJobRepository, event_bus: IEventBus) -> Iterator[ITaskService]:
    config = Config()
    service = TaskJobService(config=config, repository=task_job_repository, event_bus=event_bus)
    try:
        yield service
    finally:
        service.threadpool.shutdown(wait=True)


@pytest.fixture
def task_job_repository() -> TaskJobRepository:
    return TaskJobRepository()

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

import contextlib
import os
import shutil
import sys
import tempfile
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest
import redis
import yaml
from docker.errors import DockerException  # type: ignore[import-untyped]
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.pool import NullPool
from testcontainers.community.postgres import PostgresContainer
from testcontainers.community.redis import RedisContainer
from typing_extensions import override

from antarest.core.persistence import upgrade_db
from antarest.dbmodel import Base
from antarest.login.model import init_admin_user


@dataclass(frozen=True)
class RedisEndpoint:
    host: str
    port: int


@dataclass(frozen=True)
class TestResources:
    db_url: str
    redis: RedisEndpoint | None


def use_testcontainers(config: pytest.Config) -> bool:
    """
    Single source of truth deciding whether integration tests run against
    PostgreSQL + Redis testcontainers or SQLite + in-memory backends.
    """
    if sys.platform != "linux":
        return False
    if bool(config.getoption("--sqlite", default=False)):
        return False
    if os.environ.get("ANTAREST_TEST_SQLITE", "").strip().lower() in {"1", "true", "yes"}:
        return False
    return True


class IntegrationBackend(ABC):
    @abstractmethod
    def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def stop(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def test_resources(self, tmp_path: Path) -> AbstractContextManager[TestResources]:
        raise NotImplementedError


class SqliteMemoryBackend(IntegrationBackend):
    def __init__(self) -> None:
        self._tmp_dir: Path | None = None
        self._template_db: Path | None = None

    @override
    def start(self) -> None:
        self._tmp_dir = Path(tempfile.mkdtemp(prefix="antarest_sqlite_tpl_"))
        db_path = self._tmp_dir / "db.sqlite"
        engine = create_engine(f"sqlite:///{db_path}", echo=False)
        try:
            Base.metadata.create_all(engine)
            init_admin_user(engine, {}, "admin")
        finally:
            engine.dispose()
        self._template_db = db_path

    @override
    def stop(self) -> None:
        if self._tmp_dir is not None:
            shutil.rmtree(self._tmp_dir, ignore_errors=True)
        self._tmp_dir = None
        self._template_db = None

    @override
    @contextmanager
    def test_resources(self, tmp_path: Path) -> Iterator[TestResources]:
        if self._template_db is None:
            raise RuntimeError("SqliteMemoryBackend has not been started")
        db_path = tmp_path / "db.sqlite"
        shutil.copyfile(self._template_db, db_path)
        yield TestResources(db_url=f"sqlite:///{db_path}", redis=None)


class PostgresRedisBackend(IntegrationBackend):
    POSTGRES_IMAGE = "postgres:14"
    POSTGRES_COMMAND = [
        "postgres",
        "-c",
        "fsync=off",
        "-c",
        "synchronous_commit=off",
        "-c",
        "full_page_writes=off",
    ]
    REDIS_IMAGE = "redis:7-alpine"
    TEMPLATE_DB_NAME = "tpl_antarest"

    def __init__(self) -> None:
        self._pg_container: PostgresContainer | None = None
        self._redis_container: RedisContainer | None = None
        self._admin_engine: Engine | None = None
        self._redis_client: redis.Redis | None = None  # type: ignore[type-arg]
        self._redis_endpoint: RedisEndpoint | None = None
        self._base_url: URL | None = None

    def _db_url(self, db_name: str) -> str:
        if self._base_url is None:
            raise RuntimeError("PostgresRedisBackend has not been started")
        return self._base_url.set(database=db_name).render_as_string(hide_password=False)

    @override
    def start(self) -> None:
        try:
            pg = PostgresContainer(self.POSTGRES_IMAGE).with_command(self.POSTGRES_COMMAND)
            pg.start()
            self._pg_container = pg

            redis_container = RedisContainer(self.REDIS_IMAGE)
            redis_container.start()
            self._redis_container = redis_container

            self._base_url = make_url(pg.get_connection_url()).update_query_dict(
                {"gssencmode": "disable", "sslmode": "disable"}
            )
            self._admin_engine = create_engine(
                self._base_url,
                isolation_level="AUTOCOMMIT",
                pool_size=1,
                max_overflow=0,
            )

            with self._admin_engine.connect() as conn:
                conn.execute(text(f"CREATE DATABASE {self.TEMPLATE_DB_NAME}"))

            tpl_url = self._db_url(self.TEMPLATE_DB_NAME)
            self._initialize_template_db(tpl_url)

            redis_host = redis_container.get_container_host_ip()
            redis_port = int(redis_container.get_exposed_port(redis_container.port))
            self._redis_endpoint = RedisEndpoint(host=redis_host, port=redis_port)
            self._redis_client = redis_container.get_client()
        except DockerException as exc:
            self.stop()
            raise RuntimeError(
                "Docker is required to run integration tests against PostgreSQL and Redis testcontainers. "
                "Start Docker or opt out with pytest `--sqlite` / `ANTAREST_TEST_SQLITE=1`."
            ) from exc
        except Exception:
            self.stop()
            raise

    def _initialize_template_db(self, tpl_url: str) -> None:
        prev_conf = os.environ.get("ANTAREST_CONF")
        try:
            with tempfile.TemporaryDirectory(prefix="antarest_alembic_") as tmp_dir:
                config_file = Path(tmp_dir) / "config.yaml"
                config_file.write_text(yaml.safe_dump({"db": {"url": tpl_url}}))
                upgrade_db(config_file)
        finally:
            if prev_conf is None:
                os.environ.pop("ANTAREST_CONF", None)
            else:
                os.environ["ANTAREST_CONF"] = prev_conf

        tpl_engine = create_engine(tpl_url, poolclass=NullPool)
        try:
            init_admin_user(tpl_engine, {}, "admin")
        finally:
            tpl_engine.dispose()

    @override
    def stop(self) -> None:
        if self._redis_client is not None:
            with contextlib.suppress(Exception):
                self._redis_client.close()
            self._redis_client = None
        if self._admin_engine is not None:
            with contextlib.suppress(Exception):
                self._admin_engine.dispose()
            self._admin_engine = None
        if self._redis_container is not None:
            with contextlib.suppress(Exception):
                self._redis_container.stop()
            self._redis_container = None
        if self._pg_container is not None:
            with contextlib.suppress(Exception):
                self._pg_container.stop()
            self._pg_container = None
        self._redis_endpoint = None
        self._base_url = None

    @override
    @contextmanager
    def test_resources(self, tmp_path: Path) -> Iterator[TestResources]:
        if self._admin_engine is None or self._redis_client is None or self._redis_endpoint is None:
            raise RuntimeError("PostgresRedisBackend has not been started")

        db_name = f"test_{uuid.uuid4().hex}"
        with self._admin_engine.connect() as conn:
            conn.execute(text(f"CREATE DATABASE {db_name} TEMPLATE {self.TEMPLATE_DB_NAME}"))
        self._redis_client.flushall()
        try:
            yield TestResources(db_url=self._db_url(db_name), redis=self._redis_endpoint)
        finally:
            with self._admin_engine.connect() as conn:
                conn.execute(text(f"DROP DATABASE IF EXISTS {db_name} WITH (FORCE)"))

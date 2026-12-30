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

"""
Database implementation of UserResourcesDao.
"""

import uuid
from abc import abstractmethod
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from typing_extensions import override

from antarest.blobstore.service import IBlobService
from antarest.core.exceptions import UserResourceIsAFolder, UserResourceNotFound
from antarest.core.utils.sql_utils import upsert_multiple
from antarest.study.business.model.user_model import ResourceType, UserResourceDataCreation
from antarest.study.dao.api.user_resources_dao import UserResourcesDao
from antarest.study.dao.database.dao_context import DatabaseDaoBase
from antarest.study.dao.database.models.user_resources import USER_RESOURCES_TABLE

_TABLE = USER_RESOURCES_TABLE


@dataclass(frozen=True)
class _ResourceNode:
    id: str
    resource_type: ResourceType
    blob_id: str | None
    is_leaf: bool


class DatabaseUserResourcesDao(UserResourcesDao, DatabaseDaoBase):
    """Database implementation of UserResourcesDao"""

    @property
    @abstractmethod
    def blob_service(self) -> IBlobService:
        """Blobs storage service, provided by the concrete DAO."""

    @override
    def save_user_resources(self, resource_data: list[UserResourceDataCreation]) -> None:
        nodes = self._load_resources()
        rows: dict[str, dict[str, Any]] = {}

        for resource in resource_data:
            self._stage_resource(resource, nodes, rows)

        if not rows:
            return

        try:
            upsert_multiple(self._db_session, _TABLE, list(rows.values()))
        except IntegrityError as e:
            raise ValueError(f"Could not save user resources {resource_data}") from e

        self._db_session.commit()

    @override
    def delete_user_resource(self, resource_path: PurePosixPath) -> None:
        nodes = self._load_resources()
        node = nodes.get(resource_path)
        if node is None:
            raise UserResourceNotFound(str(resource_path))

        stmt = delete(_TABLE).where((_TABLE.c.study_data_id == self._study_data_id) & (_TABLE.c.id == node.id))
        self._db_session.execute(stmt)
        self._db_session.commit()

    @override
    def get_all_user_resources(self) -> list[UserResourceDataCreation]:
        nodes = self._load_resources()
        return [
            UserResourceDataCreation(path=path, resource_type=node.resource_type, blob_id=node.blob_id)
            for path, node in nodes.items()
            if node.is_leaf
        ]

    @override
    def get_user_resource(self, resource_path: PurePosixPath) -> bytes:
        nodes = self._load_resources()
        node = nodes.get(resource_path)
        if node is None:
            raise UserResourceNotFound(resource_path.as_posix())
        if node.resource_type == ResourceType.FOLDER:
            raise UserResourceIsAFolder(resource_path.as_posix())

        assert node.blob_id is not None
        return self.blob_service.get(node.blob_id)

    def _make_row(
        self,
        resource_id: str,
        name: str,
        parent_id: str | None,
        resource_type: ResourceType,
        blob_id: str | None,
    ) -> dict[str, Any]:
        return {
            "study_data_id": self._study_data_id,
            "id": resource_id,
            "name": name,
            "parent_id": parent_id,
            "resource_type": resource_type,
            "blob_id": blob_id,
        }

    def _ensure_parent_folders(
        self,
        resource_path: PurePosixPath,
        nodes: dict[PurePosixPath, _ResourceNode],
        rows: dict[str, dict[str, Any]],
    ) -> str | None:
        parent_id: str | None = None
        current_path = PurePosixPath()

        for part in resource_path.parts[:-1]:
            current_path = current_path / part
            existing = nodes.get(current_path)
            if existing is not None:
                if existing.resource_type != ResourceType.FOLDER:
                    raise ValueError(f"Cannot create 2 resources of different type at the same path '{current_path}'")
                parent_id = existing.id
                continue

            folder_id = str(uuid.uuid4())
            rows[folder_id] = self._make_row(folder_id, part, parent_id, ResourceType.FOLDER, None)
            nodes[current_path] = _ResourceNode(
                id=folder_id,
                resource_type=ResourceType.FOLDER,
                blob_id=None,
                is_leaf=False,
            )
            parent_id = folder_id

        return parent_id

    def _stage_resource(
        self,
        resource: UserResourceDataCreation,
        nodes: dict[PurePosixPath, _ResourceNode],
        rows: dict[str, dict[str, Any]],
    ) -> None:
        resource_path = resource.path
        existing = nodes.get(resource_path)
        if existing is not None:
            if resource.resource_type != existing.resource_type:
                raise ValueError(f"Cannot create 2 resources of different type at the same path '{resource_path}'")
            if resource.resource_type == ResourceType.FOLDER:
                return
            parent_id = nodes[resource_path.parent].id if len(resource_path.parts) > 1 else None
            rows[existing.id] = self._make_row(
                existing.id, resource_path.name, parent_id, ResourceType.FILE, resource.blob_id
            )
            nodes[resource_path] = _ResourceNode(
                id=existing.id, resource_type=ResourceType.FILE, blob_id=resource.blob_id, is_leaf=True
            )
            return

        parent_id = self._ensure_parent_folders(resource_path, nodes, rows)
        resource_id = str(uuid.uuid4())
        rows[resource_id] = self._make_row(
            resource_id, resource_path.name, parent_id, resource.resource_type, resource.blob_id
        )
        nodes[resource_path] = _ResourceNode(
            id=resource_id, resource_type=resource.resource_type, blob_id=resource.blob_id, is_leaf=True
        )

    def _load_resources(self) -> dict[PurePosixPath, _ResourceNode]:
        stmt = select(_TABLE).where(_TABLE.c.study_data_id == self._study_data_id)
        rows = self._db_session.execute(stmt).fetchall()

        rows_by_id = {row.id: row for row in rows}
        parent_ids = {row.parent_id for row in rows if row.parent_id is not None}
        path_cache: dict[str, PurePosixPath] = {}

        def resolve_path(node_id: str) -> PurePosixPath:
            if node_id in path_cache:
                return path_cache[node_id]

            row = rows_by_id[node_id]
            path = PurePosixPath(row.name) if row.parent_id is None else resolve_path(row.parent_id) / row.name
            path_cache[node_id] = path
            return path

        return {
            resolve_path(row.id): _ResourceNode(
                id=row.id,
                resource_type=row.resource_type,
                blob_id=row.blob_id,
                is_leaf=row.id not in parent_ids,
            )
            for row in rows
        }

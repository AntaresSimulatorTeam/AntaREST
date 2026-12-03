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

from datetime import datetime, timedelta
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from antarest.core.exceptions import (
    NotAManagedStudyException,
    StudyNotFoundError,
    TaskAlreadyRunning,
    UnsupportedOperationOnArchivedStudy,
)
from antarest.core.tasks.model import TaskType
from antarest.study.archive_service import IArchiveOutputsAccess, StudyArchiveService
from antarest.study.model import DEFAULT_WORKSPACE_NAME
from tests.helpers import create_raw_study, create_variant_study, with_admin_user

NOW = datetime(2026, 1, 1)


@pytest.fixture(name="service")
def service_fixture() -> StudyArchiveService:
    task_service = Mock()
    task_service.list_tasks.return_value = []
    task_service.add_task.return_value = "task-id"
    return StudyArchiveService(
        repository=Mock(),
        raw_study_service=Mock(),
        variant_study_service=Mock(),
        task_service=task_service,
        cache_service=Mock(),
        event_bus=Mock(),
        disk_space_repository=Mock(),
        outputs_access=Mock(spec=IArchiveOutputsAccess),
    )


@with_admin_user
def test_archive_raw_study_schedules_task(service: StudyArchiveService) -> None:
    study = create_raw_study(id="s1", workspace=DEFAULT_WORKSPACE_NAME, archived=False)
    service.repository.get.return_value = study  # type: ignore[attr-defined]
    service.variant_study_service.get_children.return_value = []  # type: ignore[attr-defined]

    assert service.archive("s1") == "task-id"

    kwargs = service.task_service.add_task.call_args.kwargs  # type: ignore[attr-defined]
    assert kwargs["task_type"] == TaskType.ARCHIVE
    assert kwargs["ref_id"] == "s1"


@with_admin_user
def test_archive_unknown_study(service: StudyArchiveService) -> None:
    service.repository.get.return_value = None  # type: ignore[attr-defined]
    with pytest.raises(StudyNotFoundError):
        service.archive("missing")


@with_admin_user
def test_archive_archived_study(service: StudyArchiveService) -> None:
    service.repository.get.return_value = create_raw_study(id="s1", archived=True)  # type: ignore[attr-defined]
    with pytest.raises(UnsupportedOperationOnArchivedStudy):
        service.archive("s1")


@with_admin_user
def test_archive_unmanaged_study(service: StudyArchiveService) -> None:
    service.repository.get.return_value = create_raw_study(id="s1", workspace="ext", archived=False)  # type: ignore[attr-defined]
    with pytest.raises(NotAManagedStudyException):
        service.archive("s1")


@with_admin_user
def test_archive_refused_when_task_running(service: StudyArchiveService) -> None:
    service.repository.get.return_value = create_raw_study(  # type: ignore[attr-defined]
        id="s1", workspace=DEFAULT_WORKSPACE_NAME, archived=False
    )
    service.variant_study_service.get_children.return_value = []  # type: ignore[attr-defined]
    service.task_service.list_tasks.return_value = [Mock()]  # type: ignore[attr-defined]
    with pytest.raises(TaskAlreadyRunning):
        service.archive("s1")
    service.task_service.add_task.assert_not_called()  # type: ignore[attr-defined]


@with_admin_user
def test_unarchive_requires_archived_study(service: StudyArchiveService) -> None:
    service.repository.get.return_value = create_raw_study(id="s1", archived=False)  # type: ignore[attr-defined]
    with pytest.raises(HTTPException) as exc:
        service.unarchive("s1")
    assert exc.value.status_code == 400


@with_admin_user
def test_unarchive_raw_study_schedules_task(service: StudyArchiveService) -> None:
    service.repository.get.return_value = create_raw_study(id="s1", archived=True)  # type: ignore[attr-defined]

    assert service.unarchive("s1") == "task-id"

    kwargs = service.task_service.add_task.call_args.kwargs  # type: ignore[attr-defined]
    assert kwargs["task_type"] == TaskType.UNARCHIVE
    assert kwargs["ref_id"] == "s1"


def test_has_active_variants(service: StudyArchiveService) -> None:
    since = NOW
    old = create_variant_study(id="old", last_access=since - timedelta(days=1), updated_at=since - timedelta(days=2))
    recent = create_variant_study(id="recent", last_access=since + timedelta(days=1))
    outputs = Mock()
    outputs.has_outputs_newer_than.return_value = False
    service._outputs_access = outputs

    service.variant_study_service.get_children.side_effect = lambda sid: {"s": [old], "old": []}[sid]  # type: ignore[attr-defined]
    assert service.has_active_variants("s", since) is False

    outputs.has_outputs_newer_than.return_value = True
    assert service.has_active_variants("s", since) is True

    service.variant_study_service.get_children.side_effect = lambda sid: {"s": [recent], "recent": []}[sid]  # type: ignore[attr-defined]
    outputs.has_outputs_newer_than.return_value = False
    assert service.has_active_variants("s", since) is True


def test_clear_old_snapshots_delegates(service: StudyArchiveService) -> None:
    service.variant_study_service.clear_all_snapshots.return_value = "task"  # type: ignore[attr-defined]
    assert service.clear_old_snapshots(timedelta(days=3)) == "task"
    service.variant_study_service.clear_all_snapshots.assert_called_once_with(timedelta(days=3))  # type: ignore[attr-defined]

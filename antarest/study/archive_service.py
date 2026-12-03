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
import http
import logging
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime, timedelta

from fastapi import HTTPException

from antarest.core.exceptions import (
    NotAManagedStudyException,
    StudyNotFoundError,
    TaskAlreadyRunning,
    UnsupportedOperationOnArchivedStudy,
    UnsupportedOperationOnThisStudyType,
)
from antarest.core.interfaces.cache import ICache
from antarest.core.interfaces.eventbus import IEventBus
from antarest.core.model import StudyPermissionType
from antarest.core.tasks.model import TaskListFilter, TaskResult, TaskStatus, TaskType
from antarest.core.tasks.service import ITaskNotifier, ITaskService
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.core.utils.utils import current_time
from antarest.output.storage.output_storage import OutputMetadata
from antarest.study.events import notify_study_edition
from antarest.study.model import RawStudy, Study
from antarest.study.repository import StudyDiskSpaceRepository, StudyMetadataRepository
from antarest.study.service import assert_raw, clone_raw_study
from antarest.study.storage.rawstudy.raw_study_service import RawStudyService
from antarest.study.storage.utils import assert_permission, is_managed, remove_from_cache
from antarest.study.storage.variantstudy.model.dbmodel import VariantStudy
from antarest.study.storage.variantstudy.variant_study_service import VariantStudyService

logger = logging.getLogger(__name__)


class IArchiveOutputsAccess(ABC):
    """Access to the outputs data needed to archive and unarchive studies."""

    @abstractmethod
    def list_outputs(self, study_id: str) -> list[OutputMetadata]:
        raise NotImplementedError()

    @abstractmethod
    def archive_output(self, study_id: str, output_id: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def on_study_unarchived(self, study_id: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def has_outputs_newer_than(self, study_id: str, date: datetime) -> bool:
        """Tells whether an output of the study was created or unarchived after the given date."""
        raise NotImplementedError()


class StudyArchiveService:
    """Archives and unarchives studies, along with their variants and outputs."""

    def __init__(
        self,
        repository: StudyMetadataRepository,
        raw_study_service: RawStudyService,
        variant_study_service: VariantStudyService,
        task_service: ITaskService,
        cache_service: ICache,
        event_bus: IEventBus,
        disk_space_repository: StudyDiskSpaceRepository,
        outputs_access: IArchiveOutputsAccess,
    ) -> None:
        self.repository = repository
        self.raw_study_service = raw_study_service
        self.variant_study_service = variant_study_service
        self.task_service = task_service
        self.cache_service = cache_service
        self.event_bus = event_bus
        self.disk_space_repository = disk_space_repository
        self._outputs_access = outputs_access

    def clear_old_snapshots(self, retention_time: timedelta) -> str:
        return self.variant_study_service.clear_all_snapshots(retention_time)

    def _get_study(self, uuid: str) -> Study:
        study = self.repository.get(uuid)
        if not study:
            raise StudyNotFoundError(uuid)
        return study

    def _assert_study_unarchived(self, study: Study) -> None:
        if study.archived:
            raise UnsupportedOperationOnArchivedStudy(study.id)

    def archive(
        self,
        uuid: str,
        last_access_before: datetime | None = None,
    ) -> str:
        logger.info(f"Archiving study {uuid}")
        study = self._get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)

        self._assert_study_unarchived(study)

        if isinstance(study, VariantStudy):
            return self._archive_variant(study)

        if not isinstance(study, RawStudy):
            raise UnsupportedOperationOnThisStudyType(study.id, "archive", "raw")

        if not is_managed(study):
            raise NotAManagedStudyException(study.id)

        # The variants of the study are archived with it.
        variants = self._get_descendants(uuid)
        for variant in variants:
            assert_permission(variant, StudyPermissionType.WRITE)

        self._assert_no_archiving_task([uuid, *(variant.id for variant in variants)])

        def archive_task(notifier: ITaskNotifier) -> TaskResult:
            with db():
                study_to_archive = clone_raw_study(assert_raw(self._get_study(uuid)))
                last_activity = study_to_archive.last_access or study_to_archive.updated_at
                # For automatic archiving, recheck eligibility in case the study was used after selection.
                if last_access_before is not None and (
                    last_activity is None
                    or last_activity > last_access_before
                    or self.has_active_variants(uuid, last_access_before)
                ):
                    return TaskResult(
                        success=True,
                        message="Automatic archiving skipped: study no longer eligible",
                        return_value="skipped",
                    )
                variant_ids = [variant.id for variant in reversed(self._get_descendants(uuid))]

            for variant_id in variant_ids:
                self._archive_single_variant(variant_id)

            for output in self._outputs_access.list_outputs(study_to_archive.id):
                if not output.in_study and not output.archived:
                    self._outputs_access.archive_output(study_to_archive.id, output.id)

            self.raw_study_service.archive(study_to_archive)

            with db():
                study_db = self.repository.get(uuid)
                if study_db is None:
                    raise StudyNotFoundError(uuid)
                study_db.archived = True
                self.repository.save(study_db)
                notify_study_edition(self.event_bus, study_db)
            self.disk_space_repository.invalidate(study_to_archive.id)
            return TaskResult(success=True, message="ok")

        return self.task_service.add_task(
            archive_task,
            f"Study {study.name} archiving",
            task_type=TaskType.ARCHIVE,
            ref_id=study.id,
            progress=None,
            custom_event_messages=None,
        )

    def _archive_variant(self, variant: VariantStudy) -> str:
        """
        Archives a variant study and all its descendants.

        For each of them, the outputs are archived, the snapshot is removed
        and the study is marked as archived.
        """
        # Children come first: an archived variant must never have an unarchived descendant.
        variant_ids: list[str] = []

        def collect_variant(study: Study) -> None:
            assert_permission(study, StudyPermissionType.WRITE)
            variant_ids.append(study.id)

        self.variant_study_service.walk_children(variant.id, collect_variant, bottom_first=True)

        self._assert_no_archiving_task(variant_ids)

        def archive_task(notifier: ITaskNotifier) -> TaskResult:
            for index, variant_id in enumerate(variant_ids, start=1):
                self._archive_single_variant(variant_id)
                notifier.notify_message(f"Variant study {variant_id} archived ({index}/{len(variant_ids)})")
            return TaskResult(success=True, message="ok")

        return self.task_service.add_task(
            archive_task,
            f"Study {variant.name} archiving",
            task_type=TaskType.ARCHIVE,
            ref_id=variant.id,
            progress=None,
            custom_event_messages=None,
        )

    def _archive_single_variant(self, variant_id: str) -> None:
        with db():
            if self._get_study(variant_id).archived:
                return

        # As for raw studies, the outputs stored in the directory of the study are archived with it.
        # The other ones must be scheduled for archiving before the study is marked as archived.
        outputs_access = self._outputs_access
        for output in outputs_access.list_outputs(variant_id):
            if not output.in_study and not output.archived:
                with contextlib.suppress(TaskAlreadyRunning):
                    outputs_access.archive_output(variant_id, output.id)

        with db():
            variant = self._get_study(variant_id)
            if not isinstance(variant, VariantStudy):
                raise UnsupportedOperationOnThisStudyType(variant_id, "archive", "variant")
            self.variant_study_service.archive(variant)
            notify_study_edition(self.event_bus, variant)

    def unarchive(self, uuid: str) -> str:
        study = self._get_study(uuid)
        if not study.archived:
            raise HTTPException(http.HTTPStatus.BAD_REQUEST, "Study is not archived")

        if self.task_service.list_tasks(
            TaskListFilter(
                ref_id=uuid,
                type=[TaskType.UNARCHIVE, TaskType.ARCHIVE],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
            )
        ):
            raise TaskAlreadyRunning()

        assert_permission(study, StudyPermissionType.WRITE)

        if isinstance(study, VariantStudy):
            return self._unarchive_variant(study)

        if not isinstance(study, RawStudy):
            raise UnsupportedOperationOnThisStudyType(study.id, "unarchive", "raw")

        def unarchive_task(notifier: ITaskNotifier) -> TaskResult:
            with db():
                study_to_unarchive = clone_raw_study(assert_raw(self._get_study(uuid)))

            self.raw_study_service.unarchive(study_to_unarchive)

            with db():
                study_db = self.repository.get(uuid)
                if study_db is None:
                    raise StudyNotFoundError(uuid)
                study_db.archived = False
                study_db.last_access = current_time()
                self.repository.save(study_db)
                remove_from_cache(cache=self.cache_service, root_id=uuid)
                self.disk_space_repository.invalidate(study_db.id)
                self._outputs_access.on_study_unarchived(uuid)
                notify_study_edition(self.event_bus, study_db)

            return TaskResult(success=True, message="ok")

        return self.task_service.add_task(
            unarchive_task,
            f"Study {study.name} unarchiving",
            task_type=TaskType.UNARCHIVE,
            ref_id=study.id,
            progress=None,
            custom_event_messages=None,
        )

    def _unarchive_variant(self, variant: VariantStudy) -> str:
        """
        Unarchives a variant study and its archived ancestors, but not its descendants.

        Their directories are restored, and their snapshots will be generated the next time they are accessed.
        """
        root, lineage = self.variant_study_service.repository.get_study_lineage(variant.id)
        # The reference study has to be unarchived on its own, since its data must be restored.
        if root.archived:
            raise UnsupportedOperationOnArchivedStudy(root.id)

        # Parents come first: an archived study must never have an unarchived descendant.
        variant_ids = [ancestor.id for ancestor in lineage if ancestor.archived]
        for ancestor in lineage:
            if ancestor.archived:
                assert_permission(ancestor, StudyPermissionType.WRITE)

        # The reference study is included: the variant must not be unarchived while it is being archived.
        self._assert_no_archiving_task([root.id, *(ancestor.id for ancestor in lineage)])

        def unarchive_task(notifier: ITaskNotifier) -> TaskResult:
            with db():
                for variant_id in variant_ids:
                    self._unarchive_single_variant(variant_id)
            return TaskResult(success=True, message="ok")

        return self.task_service.add_task(
            unarchive_task,
            f"Study {variant.name} unarchiving",
            task_type=TaskType.UNARCHIVE,
            ref_id=variant.id,
            progress=None,
            custom_event_messages=None,
        )

    def _unarchive_single_variant(self, variant_id: str) -> None:
        variant = self._get_study(variant_id)
        if not isinstance(variant, VariantStudy):
            raise UnsupportedOperationOnThisStudyType(variant_id, "unarchive", "variant")
        self.variant_study_service.unarchive(variant)
        self._outputs_access.on_study_unarchived(variant_id)
        notify_study_edition(self.event_bus, variant)

    def _get_descendants(self, study_id: str) -> list[VariantStudy]:
        """Returns all the variants derived from the study, parents first."""
        descendants: list[VariantStudy] = []
        for child in self.variant_study_service.get_children(study_id):
            descendants.append(child)
            descendants.extend(self._get_descendants(child.id))
        return descendants

    def has_active_variants(self, study_id: str, since: datetime) -> bool:
        """
        Tells whether a variant of the study has been used after the given date:
        it has been accessed or updated, or one of its outputs has been created or unarchived.
        """
        variants = self._get_descendants(study_id)
        if any(
            date is not None and date > since
            for variant in variants
            for date in (variant.last_access, variant.updated_at)
        ):
            return True
        # The outputs come last, since they have to be listed from their storage.
        outputs_access = self._outputs_access
        return any(outputs_access.has_outputs_newer_than(variant.id, since) for variant in variants)

    def _assert_no_archiving_task(self, study_ids: Iterable[str]) -> None:
        """Raises `TaskAlreadyRunning` if one of the studies is being archived or unarchived."""
        for study_id in study_ids:
            if self.task_service.list_tasks(
                TaskListFilter(
                    ref_id=study_id,
                    type=[TaskType.ARCHIVE, TaskType.UNARCHIVE],
                    status=[TaskStatus.RUNNING, TaskStatus.PENDING],
                )
            ):
                raise TaskAlreadyRunning()

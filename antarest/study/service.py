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
import base64
import collections
import contextlib
import enum
import http
import io
import logging
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Literal, TypeAlias, cast
from uuid import uuid4

import pandas as pd
import polars as pl
from antares.study.version import StudyVersion
from fastapi import HTTPException
from markupsafe import escape
from sqlalchemy import inspect as sa_inspect
from typing_extensions import override

from antarest.core.config import Config
from antarest.core.exceptions import (
    BadEditInstructionException,
    ChildNotFoundError,
    CommandApplicationError,
    IncorrectPathError,
    MatrixImportFailed,
    NotAManagedStudyException,
    ReferencedObjectDeletionNotAllowed,
    ResourceCreationNotAllowed,
    ResourceDeletionNotAllowed,
    StudyDeletionNotAllowed,
    StudyImportFailed,
    StudyNotFoundError,
    StudyVariantUpgradeError,
    TaskAlreadyRunning,
    UnsupportedOperationOnArchivedStudy,
    UnsupportedOperationOnThisStudyType,
    XpansionConfigurationDoesNotExist,
)
from antarest.core.filetransfer.model import FileDownloadTaskDTO
from antarest.core.filetransfer.service import FileTransferManager
from antarest.core.interfaces.cache import ICache, study_raw_cache_key
from antarest.core.interfaces.eventbus import Event, EventType, IEventBus
from antarest.core.jwt import JWTGroup
from antarest.core.model import JSON, SUB_JSON, PermissionInfo, PublicMode, StudyPermissionType
from antarest.core.requests import UserHasNotPermissionError
from antarest.core.serde.ini_reader import IniReader
from antarest.core.serde.np_array import imports_matrix_from_bytes
from antarest.core.tasks.model import TaskListFilter, TaskResult, TaskStatus, TaskType
from antarest.core.tasks.service import ITaskNotifier, ITaskService, NoopNotifier
from antarest.core.utils.archives import ArchiveFormat, archive_dir
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.core.utils.utils import StopWatch, current_time
from antarest.launcher.repository import JobResultRepository
from antarest.login.model import Group
from antarest.login.service import LoginService, UserNotFoundError
from antarest.login.utils import get_current_user, get_user_id, get_user_impersonator
from antarest.matrixstore.matrix_editor import MatrixEditInstruction
from antarest.output.model.download import MatrixIndex
from antarest.output.storage.output_storage import OutputDetails, OutputMetadata
from antarest.study.business.adequacy_patch_management import AdequacyPatchManager
from antarest.study.business.advanced_parameters_management import AdvancedParamsManager
from antarest.study.business.allocation_management import AllocationManager
from antarest.study.business.area_management import AreaManager
from antarest.study.business.areas.hydro_management import HydroManager
from antarest.study.business.areas.renewable_management import RenewableManager
from antarest.study.business.areas.reserve_certification_management import ReserveCertificationsManager
from antarest.study.business.areas.reserve_definitions_management import ReserveDefinitionsManager
from antarest.study.business.areas.reserve_symmetries_management import ReserveSymmetriesManager
from antarest.study.business.areas.st_storage_management import STStorageManager
from antarest.study.business.areas.thermal_management import ThermalManager
from antarest.study.business.binding_constraint_management import BindingConstraintManager, ConstraintFilters
from antarest.study.business.compatibility_parameters_management import CompatibilityParamsManager
from antarest.study.business.correlation_management import CorrelationManager
from antarest.study.business.district_manager import DistrictManager
from antarest.study.business.gems_managers.scenario_builder_management import GemsScenarioBuilderManager
from antarest.study.business.gems_managers.system_management import GemsSystemManagement
from antarest.study.business.general_management import GeneralManager
from antarest.study.business.layer_management import LayerManager
from antarest.study.business.link_management import LinkManager
from antarest.study.business.matrix_management import MatrixManager, MatrixManagerError
from antarest.study.business.model.area_model import AreaCreation, AreaInfo, AreaUIData, AreaUIUpdate
from antarest.study.business.model.binding_constraint_model import LinkTerm
from antarest.study.business.model.config.general_model import GeneralConfigUpdate
from antarest.study.business.model.link_model import Link, LinkUpdate
from antarest.study.business.model.reserve_certification_model import (
    StorageReserveCertification,
    ThermalReserveCertification,
)
from antarest.study.business.model.study_data_model import StudyDataDTO
from antarest.study.business.model.user_model import ResourceType, UserResourceDataCreation, UserResourceDataRemoval
from antarest.study.business.model.xpansion_model import (
    XpansionCandidate,
    XpansionCandidateCreation,
    XpansionResourceFileType,
    XpansionSettings,
    XpansionSettingsUpdate,
)
from antarest.study.business.optimization_management import OptimizationManager
from antarest.study.business.playlist_management import PlaylistManager
from antarest.study.business.reserves_global_parameters_management import ReservesGlobalParametersManager
from antarest.study.business.scenario_builder_management import ScenarioBuilderManager
from antarest.study.business.study_interface import StudyInterface
from antarest.study.business.table_mode_management import TableModeManager
from antarest.study.business.thematic_trimming_management import ThematicTrimmingManager
from antarest.study.business.timeseries_config_management import TimeSeriesConfigManager
from antarest.study.business.user_resources_management import UserResourcesManager
from antarest.study.business.xpansion_management import (
    XpansionManager,
)
from antarest.study.dao.api.study_dao import ReadOnlyStudyDao, StudyDao
from antarest.study.directory_service import DirectoryService
from antarest.study.dtos import StudySynthesis
from antarest.study.events import notify_study_creation, notify_study_edition, notify_study_map_edition
from antarest.study.model import (
    DEFAULT_WORKSPACE_NAME,
    NEW_DEFAULT_STUDY_VERSION,
    STUDY_REFERENCE_TEMPLATES,
    STUDY_VERSION_10_2,
    GlobalStudyRepairReport,
    GlobalStudyRepairRequest,
    GlobalStudyRepairType,
    MatrixFrequency,
    RawStudy,
    StorageMode,
    Study,
    StudyContentStatus,
    StudyDiskSpaceAnalysis,
    StudyFolder,
    StudyMetadataCopy,
    StudyMetadataDTO,
    StudyMetadataPatchDTO,
    StudyMetadataUpdate,
    StudyRepairAction,
    StudyRepairIssue,
    StudyRepairReport,
    StudyRepairRequest,
    StudyRepairSeverity,
    StudyRepairType,
    get_last_activity,
)
from antarest.study.repository import (
    StudyDiskSpaceRepository,
    StudyFilter,
    StudyMetadataRepository,
    StudyPagination,
    StudySortBy,
)
from antarest.study.storage.file_study_utils import check_study_path
from antarest.study.storage.matrix_profile import adjust_matrix_columns_index
from antarest.study.storage.rawstudy.model.filesystem.factory import FileStudy
from antarest.study.storage.rawstudy.model.filesystem.ini_file_node import IniFileNode
from antarest.study.storage.rawstudy.model.filesystem.inode import INode, OriginalFile
from antarest.study.storage.rawstudy.model.filesystem.matrix.input_series_matrix import InputSeriesMatrix
from antarest.study.storage.rawstudy.model.filesystem.raw_file_node import RawFileNode
from antarest.study.storage.rawstudy.raw_path_to_matrix_mapper import RawPathToMatrixMapper
from antarest.study.storage.rawstudy.raw_study_service import RawStudyService
from antarest.study.storage.storage_service import StudyStorageService
from antarest.study.storage.study_upgrader import check_versions_coherence, find_next_version
from antarest.study.storage.utils import (
    assert_permission,
    assert_permission_on_studies,
    dump_dataframe,
    extract_data_to_dir,
    extract_simulation_range_from_model,
    get_matrix_index,
    is_managed,
    is_study_folder,
    remove_from_cache,
)
from antarest.study.storage.variantstudy.business.utils import transform_command_to_dto
from antarest.study.storage.variantstudy.model.command.generate_thermal_cluster_timeseries import (
    GenerateThermalClusterTimeSeries,
)
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command.remove_user_resource import (
    RemoveUserResource,
)
from antarest.study.storage.variantstudy.model.command.replace_comments import ReplaceComments
from antarest.study.storage.variantstudy.model.command.replace_matrix import ReplaceMatrix
from antarest.study.storage.variantstudy.model.command.replace_user_resource import (
    ReplaceUserResource,
)
from antarest.study.storage.variantstudy.model.command.update_config import UpdateConfig
from antarest.study.storage.variantstudy.model.command.update_general_config import UpdateGeneralConfig
from antarest.study.storage.variantstudy.model.command.update_raw_file import UpdateRawFile
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from antarest.study.storage.variantstudy.model.command_listener.command_listener import ICommandListener
from antarest.study.storage.variantstudy.model.dbmodel import VariantStudy
from antarest.study.storage.variantstudy.model.model import CommandDTO
from antarest.study.storage.variantstudy.variant_study_service import VariantStudyService

logger = logging.getLogger(__name__)

MAX_MISSING_STUDY_TIMEOUT = 2  # days
MAX_BATCH_DELETE_SIZE = 100


def _get_matrix_from_path(study_interface: StudyInterface, matrix_path: PurePosixPath) -> pl.DataFrame:
    """We give a ReadOnlyStudyDao instead of a StudyDao, but it does not matter as we only use the getter methods."""
    mapper = RawPathToMatrixMapper(study_interface.get_study_dao())  # type: ignore
    return mapper.get_matrix_from_path(matrix_path)


def build_replace_matrix_command(
    data: SUB_JSON, url: str, context: CommandContext, study_version: StudyVersion
) -> ReplaceMatrix:
    if isinstance(data, bytes):
        # noinspection PyTypeChecker
        matrix = imports_matrix_from_bytes(data)
        if matrix is None:
            raise MatrixImportFailed("Could not parse the given matrix")
        matrix = matrix.reshape((1, 0)) if matrix.size == 0 else matrix
        return ReplaceMatrix(target=url, matrix=matrix.tolist(), command_context=context, study_version=study_version)
    assert isinstance(data, (list, str))
    return ReplaceMatrix(target=url, matrix=data, command_context=context, study_version=study_version)


OutputSelection: TypeAlias = Literal["all"] | list[str]


def _get_path_inside_user_folder(
    path: str, exception_class: type[ResourceCreationNotAllowed | ResourceDeletionNotAllowed]
) -> str:
    """
    Retrieves the path inside the `user` folder for a given user path

    Raises exception_class if the path is not located inside the `user` folder
    """
    url = [item for item in path.split("/") if item]
    if len(url) < 2 or url[0] != "user":
        raise exception_class(f"the given path isn't inside the 'User' folder: {path}")
    if url[1] == "expansion":
        raise exception_class(f"the given path is inside the `expansion` folder: {path}")
    return "/".join(url[1:])


def _infer_output_matrix_frequency(file_name: str) -> MatrixFrequency:
    """
    Infers the matrix frequency from the given URL.
    We use the fact that all Simulator output matrices end with a frequency suffix (e.g., "hourly", "daily", etc.)
    """
    try:
        return MatrixFrequency(file_name.split("-")[-1])
    except Exception as e:
        raise ValueError(f"Unable to infer matrix frequency from file name: {file_name}") from e


def assert_raw(study: Study) -> RawStudy:
    if not isinstance(study, RawStudy):
        raise TypeError("Study must be a RawStudy")
    return study


def clone_raw_study(study: RawStudy) -> RawStudy:
    """
    Build a transient copy of a raw study that can safely be used outside a DB session.
    """
    attrs = {a.key: getattr(study, a.key) for a in sa_inspect(study).mapper.column_attrs}
    return RawStudy(**attrs)


class ArchiveConsistencyState(enum.StrEnum):
    CONSISTENT_ARCHIVED = "consistent_archived"
    CONSISTENT_UNARCHIVED = "consistent_unarchived"
    DB_UNARCHIVED_ONLY_ARCHIVE = "db_unarchived_only_archive"
    DB_ARCHIVED_ONLY_STUDY = "db_archived_only_study"
    AMBIGUOUS = "ambiguous"
    MISSING_DATA = "missing_data"


@dataclass(frozen=True)
class ArchiveConsistencyRepairSpec:
    action_code: str
    action_description: str
    target_archived: bool
    issue_message: str


def get_archive_consistency_state(
    *,
    archived_in_db: bool,
    archive_exists: bool,
    study_exists: bool,
) -> ArchiveConsistencyState:
    if archived_in_db and archive_exists and not study_exists:
        return ArchiveConsistencyState.CONSISTENT_ARCHIVED
    if not archived_in_db and not archive_exists and study_exists:
        return ArchiveConsistencyState.CONSISTENT_UNARCHIVED
    if not archived_in_db and archive_exists and not study_exists:
        return ArchiveConsistencyState.DB_UNARCHIVED_ONLY_ARCHIVE
    if archived_in_db and not archive_exists and study_exists:
        return ArchiveConsistencyState.DB_ARCHIVED_ONLY_STUDY
    if archive_exists and study_exists:
        return ArchiveConsistencyState.AMBIGUOUS
    return ArchiveConsistencyState.MISSING_DATA


class TaskProgressRecorder(ICommandListener):
    def __init__(self, notifier: ITaskNotifier) -> None:
        self.notifier = notifier

    @override
    def notify_progress(self, progress: int) -> None:
        return self.notifier.notify_progress(progress)


class ThermalClusterTimeSeriesGeneratorTask:
    """
    Task to generate thermal clusters time series
    """

    def __init__(
        self,
        _study_id: str,
        repository: StudyMetadataRepository,
        storage_service: StudyStorageService,
        event_bus: IEventBus,
        study_interface_supplier: Callable[[Study], StudyInterface],
        thermal_outage_details: bool,
    ):
        self._study_id = _study_id
        self.repository = repository
        self.storage_service = storage_service
        self.event_bus = event_bus
        self.study_interface_supplier = study_interface_supplier
        self.thermal_outage_details = thermal_outage_details

    def _generate_timeseries(self, notifier: ITaskNotifier) -> None:
        """Run the task (lock the database)."""
        command_context = self.storage_service.variant_study_service.command_factory.command_context
        listener = TaskProgressRecorder(notifier=notifier)
        with db():
            study = self.repository.one(self._study_id)
            study_version = StudyVersion.parse(study.version)
            command = GenerateThermalClusterTimeSeries(
                command_context=command_context,
                study_version=study_version,
                thermal_outage_details=self.thermal_outage_details,
            )
            self.study_interface_supplier(study).add_commands([command], listener)
            notify_study_edition(self.event_bus, study)

    def run_task(self, notifier: ITaskNotifier) -> TaskResult:
        msg = f"Generating thermal timeseries for study '{self._study_id}'"
        notifier.notify_message(msg)
        self._generate_timeseries(notifier)
        msg = f"Successfully generated thermal timeseries for study '{self._study_id}'"
        notifier.notify_message(msg)
        return TaskResult(success=True, message=msg)

    # Make `ThermalClusterTimeSeriesGeneratorTask` object callable
    __call__ = run_task


class StudyUpgraderTask:
    """
    Task to perform a study upgrade.
    """

    def __init__(
        self,
        study_id: str,
        target_version: StudyVersion,
        *,
        repository: StudyMetadataRepository,
        storage_service: StudyStorageService,
        cache_service: ICache,
        event_bus: IEventBus,
    ):
        self._study_id = study_id
        self._target_version = target_version
        self.repository = repository
        self.storage_service = storage_service
        self.cache_service = cache_service
        self.event_bus = event_bus

    def _upgrade_study(self) -> None:
        """Run the task (lock the database)."""
        with db():
            study_to_upgrade = self.repository.one(self._study_id)

            self.storage_service.raw_study_service.upgrade_study(study_to_upgrade, self._target_version)

            remove_from_cache(self.cache_service, study_to_upgrade.id)
            study_to_upgrade.version = f"{self._target_version:2d}"
            self.repository.save(study_to_upgrade)
            notify_study_edition(self.event_bus, study_to_upgrade)

    def run_task(self, notifier: ITaskNotifier) -> TaskResult:
        """
        Run the study upgrade task.

        Args:
            notifier: function used to emit user messages.

        Returns:
            The result of the task is always `success=True`.
        """
        # The call to `_upgrade_study` may raise an exception, which will be
        # handled in the task service (see: `TaskJobService._run_task`)
        msg = f"Upgrade study '{self._study_id}' to version {self._target_version}"
        notifier.notify_message(msg)
        self._upgrade_study()
        msg = f"Successfully upgraded study '{self._study_id}' to version {self._target_version}"
        notifier.notify_message(msg)
        return TaskResult(success=True, message=msg)

    # Make `StudyUpgraderTask` object is callable
    __call__ = run_task


class RawStudyInterface(StudyInterface):
    """
    Raw study business domain interface.

    Provides data from raw study service and applies commands instantly
    on underlying files.
    """

    def __init__(
        self,
        raw_service: RawStudyService,
        variant_service: VariantStudyService,
        user_service: LoginService,
        repository: StudyMetadataRepository,
        study: RawStudy,
    ):
        self._raw_study_service = raw_service
        self._variant_study_service = variant_service
        self._user_service = user_service
        self._repository = repository
        self._study = study
        self._cached_file_study: FileStudy | None = None
        self._version = StudyVersion.parse(self._study.version)
        self._matrix_service = self._raw_study_service._matrix_service

    @override
    @property
    def id(self) -> str:
        return self._study.id

    @override
    @property
    def version(self) -> StudyVersion:
        return self._version

    @override
    def get_study_dao(self) -> ReadOnlyStudyDao:
        return self._get_dao().read_only()

    @override
    def add_commands(self, commands: Sequence[ICommand], listener: ICommandListener | None = None) -> None:
        study = self._study

        # Build DAO based on storage mode
        dao = self._get_dao()

        # Apply all commands
        should_invalidate_cache = False
        for command in commands:
            result = command.apply(dao, listener)
            if result.should_invalidate_cache:
                should_invalidate_cache = True
            if not result.status:
                raise CommandApplicationError(result.message)

        # Handle cache invalidation
        if should_invalidate_cache:
            remove_from_cache(self._raw_study_service.cache, study.id)
        else:
            dao.update_cache()

        # Update editor metadata
        self._update_editor_and_lastsave(dao)

        # Notify changes to child variants
        self._variant_study_service.on_parent_change(study.id)

    def _get_dao(self) -> StudyDao:
        return self._raw_study_service.get_study_dao(self._study)

    @override
    def update_study_metadata(self, metadata: StudyMetadataUpdate) -> None:
        self._get_dao().update_antares_file(metadata)

    def _update_editor_and_lastsave(self, dao: StudyDao) -> None:
        user = self._user_service.get_identity(get_user_impersonator())
        if user:
            user_name = user.name or ""
            last_save = current_time().timestamp()
            # Update file (no-op for database storage mode)
            dao.update_antares_file(StudyMetadataUpdate(editor=user_name, last_save=last_save))
            # Update DB metadata
            self._study.editor = user_name
            self._study.updated_at = current_time()
            self._repository.save(self._study)


class VariantStudyInterface(StudyInterface):
    """
    Variant study business domain interface.

    Provides data from variant study service and simply append commands
    to the variant.
    """

    def __init__(self, variant_service: VariantStudyService, study: VariantStudy):
        self._variant_service = variant_service
        self._study = study
        self._version = StudyVersion.parse(self._study.version)

    @override
    @property
    def id(self) -> str:
        return self._study.id

    @override
    @property
    def version(self) -> StudyVersion:
        return self._version

    @override
    def get_study_dao(self) -> ReadOnlyStudyDao:
        return self._variant_service.get_study_dao(self._study).read_only()

    @override
    def add_commands(self, commands: Sequence[ICommand], listener: ICommandListener | None = None) -> None:
        self._variant_service.append_commands(self._study.id, transform_command_to_dto(commands, force_aggregate=True))

    @override
    def update_study_metadata(self, metadata: StudyMetadataUpdate) -> None:
        """
        If the study is stored on the filesystem, some of its metadata is duplicated.
        They are stored in DB and on the disk.
        When updating the metadata, we store the new data in DB and increment the `commands_list_version` table.
        This way, the variant snapshot will be re-generated with the metadata stored in DB for future operations.
        """
        self._study.updated_at = current_time()
        if self._study.storage_mode == StorageMode.FILESYSTEM:
            self._variant_service.repository.increment_commands_list_version(self._study.id)
        self._variant_service.repository.save(self._study)


class IOutputsAccess(ABC):
    """
    Access to outputs data.

    The abstraction is quite leaky: the behaviour for outputs stored in-study is kept
    unchanged for backward compat, and stays mainly implemented in raw study service.

    Lightweight interface to the output service, with only a few methods that are legitimate to
    use by studies being an aggregate of study input data and output data.
    """

    @abstractmethod
    def list_outputs(self, study_id: str) -> list[OutputMetadata]:
        raise NotImplementedError()

    @abstractmethod
    def get_outputs_details(self, study_id: str) -> dict[str, OutputDetails]:
        raise NotImplementedError()

    @abstractmethod
    def copy_output(self, src_study_id: str, target_study_id: str, output_id: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def delete_output(self, study_id: str, output_id: str) -> None:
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

    @abstractmethod
    def get_disk_usage(self, study_id: str, output_id: str) -> int:
        raise NotImplementedError()

    @abstractmethod
    def write_output_to_dir(self, study_id: str, output_id: str, parent_dir: Path) -> None:
        raise NotImplementedError()

    @abstractmethod
    def import_outputs(self, outputs_dir: Path, study_id: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def get_output_time_index(self, study_id: str, output_id: str, frequency: MatrixFrequency) -> MatrixIndex:
        raise NotImplementedError()

    @abstractmethod
    def get_output_raw_content(self, study_id: str, output_id: str, url: list[str], formatted: bool) -> Any:
        raise NotImplementedError()

    @abstractmethod
    def get_output_matrix_as_dataframe(
        self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
    ) -> pd.DataFrame:
        raise NotImplementedError()

    @abstractmethod
    def get_output_original_file(self, study_id: str, output_id: str, url: list[str]) -> OriginalFile:
        raise NotImplementedError()


class StudyService:
    """
    Storage module facade service to handle studies management.
    """

    def __init__(
        self,
        raw_study_service: RawStudyService,
        variant_study_service: VariantStudyService,
        directory_service: DirectoryService,
        command_context: CommandContext,
        user_service: LoginService,
        repository: StudyMetadataRepository,
        job_result_repository: JobResultRepository,
        event_bus: IEventBus,
        file_transfer_manager: FileTransferManager,
        task_service: ITaskService,
        cache_service: ICache,
        config: Config,
        disk_space_repository: StudyDiskSpaceRepository | None = None,
    ):
        self.storage_service = StudyStorageService(raw_study_service, variant_study_service)
        self.user_service = user_service
        self.directory_service = directory_service
        self.repository = repository
        self.disk_space_repository = disk_space_repository or StudyDiskSpaceRepository()
        self.job_result_repository = job_result_repository
        self.event_bus = event_bus
        self.file_transfer_manager = file_transfer_manager
        self.task_service = task_service
        self.area_manager = AreaManager(command_context)
        self.layer_manager = LayerManager(command_context)
        self.district_manager = DistrictManager(command_context)
        self.links_manager = LinkManager(command_context)
        self.general_manager = GeneralManager(command_context)
        self.thematic_trimming_manager = ThematicTrimmingManager(command_context)
        self.optimization_manager = OptimizationManager(command_context)
        self.adequacy_patch_manager = AdequacyPatchManager(command_context)
        self.advanced_parameters_manager = AdvancedParamsManager(command_context)
        self.compatibility_parameters_manager = CompatibilityParamsManager(command_context)
        self.reserves_global_parameters_manager = ReservesGlobalParametersManager(command_context)
        self.reserve_definitions_manager = ReserveDefinitionsManager(command_context)
        self.reserve_symmetries_manager = ReserveSymmetriesManager(command_context)
        self.reserve_certifications_manager = ReserveCertificationsManager(command_context)
        self.hydro_manager = HydroManager(command_context)
        self.allocation_manager = AllocationManager(command_context)
        self.renewable_manager = RenewableManager(command_context)
        self.thermal_manager = ThermalManager(command_context)
        self.st_storage_manager = STStorageManager(command_context)
        self.ts_config_manager = TimeSeriesConfigManager(command_context)
        self.playlist_manager = PlaylistManager(command_context)
        self.scenario_builder_manager = ScenarioBuilderManager(command_context)
        self.xpansion_manager = XpansionManager(command_context)
        self.matrix_manager = MatrixManager(command_context)
        self.binding_constraint_manager = BindingConstraintManager(command_context)
        self.correlation_manager = CorrelationManager(command_context)
        self.table_mode_manager = TableModeManager(
            self.area_manager,
            self.links_manager,
            self.thermal_manager,
            self.renewable_manager,
            self.st_storage_manager,
            self.binding_constraint_manager,
        )
        self.user_resources_manager = UserResourcesManager(command_context)
        self.gems_scenario_builder_manager = GemsScenarioBuilderManager(command_context)
        self.gems_system_manager = GemsSystemManagement(command_context)
        self.cache_service = cache_service
        self.config = config
        self.on_deletion_callbacks: list[Callable[[str], None]] = []
        self._outputs_access: IOutputsAccess | None = None

    def register_output_access(self, output_access: IOutputsAccess) -> None:
        """
        Study and output features have some dependencies on each other, therefore we need to
        register one of them after construction.
        """
        self._outputs_access = output_access

    def _get_outputs_access(self) -> IOutputsAccess:
        if not self._outputs_access:
            raise RuntimeError("Access to outputs from study service is not registered")
        return self._outputs_access

    def add_on_deletion_callback(self, callback: Callable[[str], None]) -> None:
        self.on_deletion_callbacks.append(callback)

    def _on_study_delete(self, uuid: str) -> None:
        """Run all callbacks"""
        for callback in self.on_deletion_callbacks:
            callback(uuid)

    def get(self, uuid: str, url: str, depth: int, formatted: bool) -> JSON:
        """
        Get study data inside filesystem
        Args:
            uuid: study uuid
            url: route to follow inside study structure
            depth: depth to expand tree when route matched
            formatted: indicate if raw files must be parsed and formatted

        Returns: data study formatted in json

        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)

        file_study = self.get_file_study(study)
        parts = [item for item in url.split("/") if item]

        if url == "" and depth == -1:
            # Means we're asking for `Debug` view
            cache_id = study_raw_cache_key(study.id)
            from_cache = self.cache_service.get(cache_id)
            if from_cache is not None:
                logger.info(f"Raw Study {study.id} read from cache")
                data = from_cache
            else:
                data = file_study.tree.get(parts, depth=depth, formatted=formatted)
                self.cache_service.put(cache_id, data)
                logger.info(f"Cache new entry from RawStudyService (studyID: {study.id})")

        else:
            data = file_study.tree.get(parts, depth, formatted)

        del file_study
        return data

    def get_file(self, uuid: str, url: str) -> OriginalFile:
        """
        retrieve a file from a study folder

        Args:
            uuid: study uuid
            url: route to follow inside study structure

        Returns: data study formatted in json

        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)

        parts = [item for item in url.split("/") if item]

        # We need to handle the output case separately
        if parts[0] == "output":
            output_id = parts[1]
            return self._get_outputs_access().get_output_original_file(uuid, output_id, list(parts[2:]))

        if study.storage_mode == StorageMode.DATABASE:
            # We only support fetching matrices
            dataframe = _get_matrix_from_path(self.get_study_interface(study), PurePosixPath(url))
            buffer = io.BytesIO()
            dump_dataframe(dataframe, buffer)
            content = buffer.getvalue()
            return OriginalFile(suffix=".txt", filename=f"{parts[-1]}.txt", content=content)

        file_study = self.get_file_study(study)
        file_node = file_study.tree.get_node(parts)
        return file_node.get_file_content()

    def get_comments(self, study_id: str) -> str:
        """
        Get the comments of a study.

        Args:
            study_id: The ID of the study.

        Returns: textual comments of the study.
        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.READ)

        return self.get_study_interface(study).get_study_dao().get_comments()

    def set_comments(self, uuid: str, comments: str) -> None:
        """
        Replace data inside study.

        Args:
            uuid: study id
            comments: new comments to replace

        Returns: new data replaced

        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)

        study_interface = self.get_study_interface(study)
        command_context = self.storage_service.variant_study_service.command_factory.command_context
        command = ReplaceComments(
            comments=comments,
            study_version=study_interface.version,
            command_context=command_context,
        )
        study_interface.add_commands([command])

    def get_studies_information(
        self,
        study_filter: StudyFilter,
        sort_by: StudySortBy | None = None,
        pagination: StudyPagination = StudyPagination(),
    ) -> dict[str, StudyMetadataDTO]:
        """
        Get information for matching studies of a search query.
        Args:
            study_filter: filtering parameters
            sort_by: how to sort the db query results
            pagination: set offset and limit for db query

        Returns: List of study information
        """
        logger.info("Retrieving matching studies")
        matching_studies = self.repository.get_all(study_filter=study_filter, sort_by=sort_by, pagination=pagination)
        logger.info("Studies retrieved")

        return self._build_studies_information(matching_studies, should_raise=False)

    def count_studies(self, study_filter: StudyFilter) -> int:
        """
        Get number of matching studies.
        Args:
            study_filter: filtering parameters

        Returns: total number of studies matching the filtering criteria
        """
        return self.repository.count_studies(study_filter=study_filter)

    def _build_studies_information(self, studies: Sequence[Study], should_raise: bool) -> dict[str, StudyMetadataDTO]:
        # Bulk optimization: pre-calculate all directory paths in one query
        directory_ids = [study.directory_id for study in studies if study.directory_id is not None]
        directory_paths = self.directory_service.get_directory_paths_bulk(directory_ids)

        result = {}
        # Build study metadata with pre-calculated paths
        for study in studies:
            folder_path = None
            if study.directory_id:
                dir_path = directory_paths.get(study.directory_id, "")
                folder_path = f"{dir_path}/{study.id}" if dir_path else study.id

            try:
                study_metadata = self.storage_service.get_storage(study).get_study_information(study, folder_path)
                result[study_metadata.id] = study_metadata
            except Exception as e:
                logger.warning("Failed to build study %s (%s) metadata", study.id, study.path, exc_info=e)
                if should_raise:
                    raise

        return result

    def get_study_information(self, uuid: str) -> StudyMetadataDTO:
        """
        Retrieve study information.

        Args:
            uuid: The UUID of the study.

        Returns:
            Information about the study.
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        logger.info("Study metadata requested for study %s by user %s", uuid, get_user_id())
        # TODO: Debounce this with an "update_study_last_access" method updating only every few seconds.
        study.last_access = current_time()
        self.repository.save(study)

        return self._build_studies_information([study], should_raise=True)[study.id]

    def update_study_information(self, uuid: str, metadata_patch: StudyMetadataPatchDTO) -> StudyMetadataDTO:
        """
        Update study metadata
        Args:
            uuid: study uuid
            metadata_patch: metadata patch
        """
        logger.info("updating study %s metadata for user %s", uuid, get_user_id())
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)

        study_interface = self.get_study_interface(study)

        if metadata_patch.horizon:
            command = UpdateGeneralConfig(
                parameters=GeneralConfigUpdate(horizon=metadata_patch.horizon),
                command_context=self.storage_service.variant_study_service.command_factory.command_context,
                study_version=study_interface.version,
            )
            study_interface.add_commands([command])

        if metadata_patch.author or metadata_patch.name:
            study_metadata = StudyMetadataUpdate(author=metadata_patch.author, name=metadata_patch.name)
            study_interface.update_study_metadata(study_metadata)

        if metadata_patch.name:
            study.name = metadata_patch.name
        if metadata_patch.author:
            study.author = metadata_patch.author
        if metadata_patch.horizon:
            study.horizon = metadata_patch.horizon

        self.repository.save(study)

        if metadata_patch.tags is not None:
            self.repository.update_tags(study, metadata_patch.tags)

        notify_study_edition(self.event_bus, study)

        remove_from_cache(cache=self.cache_service, root_id=study.id)
        return self.get_study_information(study.id)

    def check_study_access(self, uuid: str, permission: StudyPermissionType) -> Study:
        study = self.get_study(uuid)
        assert_permission(study, permission)
        self.assert_study_unarchived(study)
        return study

    def invalidate_cache(self, uuid: str) -> None:
        """Drop the study cache so the next read rebuilds its config from disk."""
        study = self.get_study(uuid)
        logger.info(f"Invalidating cache for study {study.id}")
        remove_from_cache(cache=self.cache_service, root_id=study.id)

    def get_study_interface(self, study: Study) -> StudyInterface:
        """
        Creates the business interface to a particular study.
        """
        if isinstance(study, VariantStudy):
            return VariantStudyInterface(
                self.storage_service.variant_study_service,
                study,
            )
        elif isinstance(study, RawStudy):
            return RawStudyInterface(
                self.storage_service.raw_study_service,
                self.storage_service.variant_study_service,
                self.user_service,
                self.repository,
                study,
            )
        else:
            raise ValueError(f"Unsupported study type '{study.type}'")

    def get_file_study(self, study: Study) -> FileStudy:
        return self.storage_service.get_storage(study).get_study_dao(study).get_file_study()

    def create_study(
        self,
        study_name: str,
        version: StudyVersion | None,
        group_ids: list[str],
        storage_mode: StorageMode = StorageMode.FILESYSTEM,
        directory: str = "",
    ) -> str:
        """
        Creates a study with the specified study name, version, group IDs, and storage mode.

        Args:
            study_name: The name of the study to create.
            version: The version number of the study to choose the template for creation.
            group_ids: A possibly empty list of user group IDs to associate with the study.
            directory: Optional directory path where the study will be created (e.g., 'project/subfolder').
            storage_mode: The storage mode for the study (FILESYSTEM or DATABASE).

        Returns:
            str: The ID of the newly created study.

        Raises:
            UserHasNotPermissionError: If the user doesn't have permission for the specified groups.
        """
        owner, groups = self._validate_and_prepare_permissions(group_ids)

        sid = str(uuid4())
        study_path = self.config.get_workspace_path() / sid

        author = self.get_user_name()

        directory_id = self.directory_service.get_directory_by_path(directory)

        now_utc = current_time()
        raw = RawStudy(
            id=sid,
            name=study_name,
            workspace=DEFAULT_WORKSPACE_NAME,
            path=str(study_path) if storage_mode == StorageMode.FILESYSTEM else None,
            author=author,
            editor=author,
            created_at=now_utc,
            updated_at=now_utc,
            version=f"{version or NEW_DEFAULT_STUDY_VERSION:ddd}",
            storage_mode=storage_mode,
            directory_id=directory_id,
            owner=owner,
            groups=groups,
        )

        raw.content_status = StudyContentStatus.VALID
        self.repository.save(raw)
        self.storage_service.raw_study_service.create_study_dao(raw)

        notify_study_creation(self.event_bus, raw)

        logger.info("study %s created by user %s with storage_mode=%s", raw.id, get_user_id(), storage_mode)
        return str(raw.id)

    def get_user_name(self) -> str:
        """
        Returns the user's name
        If the logged user is a "bot" (i.e., an application's token), it returns the token's author name.
        """
        user = get_current_user()
        if user:
            user_id = user.impersonator if user.type == "bots" else user.id
            if curr_user := self.user_service.get_user(user_id):
                return curr_user.to_dto().name
        return "Unknown"

    def get_study_synthesis(self, study_id: str) -> StudySynthesis:
        """
        Get the synthesis of a study.

        Args:
            study_id: The ID of the study.

        Returns: study synthesis
        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.READ)
        study.last_access = current_time()
        self.repository.save(study)
        input_synthesis = self.get_study_interface(study).get_study_dao().get_synthesis()
        outputs = self._get_outputs_access().get_outputs_details(study.id)
        return StudySynthesis.aggregate(input_synthesis, outputs)

    def get_matrix_startdate(self, study_id: str, path: str) -> MatrixIndex:
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.READ)

        path_components = path.strip().strip("/").split("/")
        if not path_components or len(path_components) <= 2 or path_components[0] not in {"input", "output"}:
            raise IncorrectPathError(f"The provided path does not point to a valid matrix: '{path}'")

        # We need to differentiate input from output matrices
        if path_components[0] == "output":
            output_id = path_components[1]
            frequency = _infer_output_matrix_frequency(path_components[-1])
            return self._get_outputs_access().get_output_time_index(study_id, output_id, frequency)

        dao = self.get_study_interface(study).get_study_dao()
        # We can give a readOnly Dao as we won't use the save methods
        mapper = RawPathToMatrixMapper(dao)  # type: ignore
        matrix_frequency = mapper.get_matrix_frequency_from_path(PurePosixPath(path))
        simulation_range = extract_simulation_range_from_model(dao.get_general_config())
        return get_matrix_index(simulation_range, False, matrix_frequency)

    def remove_duplicates(self) -> None:
        duplicates = self.repository.list_duplicates()
        ids: list[str] = []
        # ids with same path
        duplicates_by_path = collections.defaultdict(list)
        for study_id, path in duplicates:
            duplicates_by_path[path].append(study_id)
        for path, study_ids in duplicates_by_path.items():
            ids.extend(study_ids[1:])
        if ids:  # Check if ids is not empty
            self.repository.delete(*ids)

    def sync_studies_on_disk(
        self, folders: list[StudyFolder], directory: Path | None = None, recursive: bool = True
    ) -> None:
        """
        Used by watcher to send list of studies present on filesystem.

        Args:
            folders: list of studies currently present on folder
            directory: directory of studies that will be watched
            recursive: if False, the delta will apply only to the studies in "directory", otherwise
                it will apply to all studies having a path that descend from "directory".

        Returns:

        """
        now = current_time()
        clean_up_missing_studies_threshold = now - timedelta(days=MAX_MISSING_STUDY_TIMEOUT)
        all_studies = self.repository.get_all_raw()

        all_studies = [study for study in all_studies if not is_managed(study)]
        if directory:
            if recursive:
                all_studies = [
                    raw_study for raw_study in all_studies if directory in check_study_path(raw_study).parents
                ]
            else:
                all_studies = [
                    raw_study for raw_study in all_studies if directory == check_study_path(raw_study).parent
                ]
        folders = [folder for folder in folders if folder.workspace != DEFAULT_WORKSPACE_NAME]
        studies_by_path_workspace = {(study.workspace, study.path): study for study in all_studies}

        # delete orphan studies on database
        # key should be workspace, path to sync correctly studies with same path in different workspace
        workspace_paths = [(f.workspace, str(f.path)) for f in folders]

        for study in all_studies:
            if (
                isinstance(study, RawStudy)
                and not study.archived
                and (study.workspace, study.path) not in workspace_paths
            ):
                if not study.missing:
                    logger.info(
                        "Study %s at %s is not present in disk and will be marked for deletion in %i days",
                        study.id,
                        study.path,
                        MAX_MISSING_STUDY_TIMEOUT,
                    )
                    study.missing = now
                    self.repository.save(study)
                    self.event_bus.push(
                        Event(
                            type=EventType.STUDY_DELETED,
                            payload=study.to_enhanced_json_summary(),
                            permissions=PermissionInfo.from_study(study),
                        )
                    )

                if study.missing and study.missing < clean_up_missing_studies_threshold:
                    logger.info(
                        "Study %s at %s is not present in disk and will be deleted",
                        study.id,
                        study.path,
                    )
                    self.repository.delete(study.id)

        # Add new studies
        study_paths = [(study.workspace, study.path) for study in all_studies if study.missing is None]
        missing_studies = {(study.workspace, study.path): study for study in all_studies if study.missing is not None}
        for folder in folders:
            study_path = str(folder.path)
            workspace = folder.workspace
            if (workspace, study_path) not in study_paths:
                try:
                    if (workspace, study_path) not in missing_studies.keys():
                        base_path = self.config.storage.workspaces[folder.workspace].path
                        dir_name = folder.path.relative_to(base_path)
                        study = RawStudy(
                            id=str(uuid4()),
                            name=folder.path.name,
                            path=study_path,
                            folder=str(dir_name),
                            workspace=workspace,
                            owner=None,
                            groups=folder.groups,
                            public_mode=PublicMode.FULL if len(folder.groups) == 0 else PublicMode.NONE,
                        )
                        logger.info(
                            "Study at %s appears on disk and will be added as %s",
                            study.path,
                            study.id,
                        )
                    else:
                        study = missing_studies[(workspace, study_path)]
                        study.missing = None
                        logger.info(
                            "Study at %s re appears on disk and will be added as %s",
                            study.path,
                            study.id,
                        )

                    self.storage_service.raw_study_service.update_from_raw_metadata(study)

                    logger.warning("Skipping study format error analysis")
                    # TODO re enable this on an async worker
                    # study.content_status = self._analyse_study(study)

                    self.repository.save(study)
                    notify_study_creation(self.event_bus, study)
                except Exception as e:
                    logger.error(f"Failed to add study {folder.path}", exc_info=e)
            elif directory and (workspace, study_path) in studies_by_path_workspace:
                existing_study = studies_by_path_workspace[(workspace, study_path)]
                if self.storage_service.raw_study_service.update_name_and_version_from_raw_meta(existing_study):
                    self.repository.save(existing_study)

    def delete_missing_studies(self) -> None:
        """
        Removes from the database any non-archived desktop studies whose folders
        no longer exist on disk. Used to clean up orphaned study entries.
        """
        all_studies = self.repository.get_all_raw()
        desktop_studies = [
            study
            for study in all_studies
            if study.workspace != DEFAULT_WORKSPACE_NAME and isinstance(study, RawStudy) and not study.archived
        ]

        def get_path(study: RawStudy) -> Path:
            wp = self.config.get_workspace_path(workspace=study.workspace)
            return wp / str(study.folder)

        missing_studies = [study for study in desktop_studies if not is_study_folder(get_path(study))]

        # delete orphan studies on database
        ids = [study.id for study in missing_studies]
        if ids:
            self.repository.delete(*ids)
            for study in missing_studies:
                self.event_bus.push(
                    Event(
                        type=EventType.STUDY_DELETED,
                        payload=study.to_enhanced_json_summary(),
                        permissions=PermissionInfo.from_study(study),
                    )
                )

    def copy_study(
        self,
        src_uuid: str,
        dest_study_name: str,
        group_ids: list[str],
        use_task: bool,
        destination_folder: PurePosixPath,
        outputs_selection: OutputSelection,
    ) -> str:
        """
        Create a new study by copying a reference study.

        This method is responsible for duplicating a study, optionally including its outputs.

        Args:
            src_uuid: The source study that you want to copy.
            dest_study_name: The name for the destination study.
            group_ids: A list of groups to assign to the destination study.
            use_task: indicate if the task job service should be used
            destination_folder: The path where the destination study should be created. If not provided, the default path will be used.
            outputs_selection: selection of outputs to copy
        Returns:
            The newly created study.
        """

        src_study = self.get_study(src_uuid)
        assert_permission(src_study, StudyPermissionType.READ)
        self.assert_study_unarchived(src_study)

        owner, groups = self._validate_and_prepare_permissions(group_ids)
        directory_id = self.directory_service.get_directory_by_path(destination_folder.as_posix())

        def copy_task(notifier: ITaskNotifier) -> TaskResult:
            origin_study = self.get_study(src_uuid)
            metadata = StudyMetadataCopy(name=dest_study_name, owner=owner, groups=groups, directory_id=directory_id)
            study = self.storage_service.get_storage(origin_study).copy(origin_study, metadata)

            match outputs_selection:
                case "all":
                    output_names = [o.id for o in self._get_outputs_access().list_outputs(origin_study.id)]
                case selected_outputs:
                    output_names = selected_outputs

            for output_name in output_names:
                self._get_outputs_access().copy_output(origin_study.id, study.id, output_name)

            # Copying all jobs associated with the study
            if output_names:
                jobs = self.job_result_repository.find_by_study_and_output_ids(origin_study.id, output_names)
                new_jobs = [job.copy_jobs_for_study(study.id) for job in jobs]
                self.job_result_repository.save_all(new_jobs)

            notify_study_creation(self.event_bus, study)

            logger.info(
                "study %s copied to %s by user %s",
                origin_study,
                study.id,
                get_user_id(),
            )
            return TaskResult(
                success=True,
                message=f"Study {src_uuid} successfully copied to {study.id}",
                return_value=study.id,
            )

        if use_task:
            task_or_study_id = self.task_service.add_task(
                copy_task,
                f"Study {src_study.name} ({src_uuid}) copy",
                task_type=TaskType.COPY,
                ref_id=src_study.id,
                progress=None,
                custom_event_messages=None,
            )
        else:
            res = copy_task(NoopNotifier())
            task_or_study_id = res.return_value or ""

        return task_or_study_id

    def move_study(self, study_id: str, folder_dest: str) -> None:
        study = self.get_study(study_id)
        if not is_managed(study):
            raise NotAManagedStudyException(study_id)
        if isinstance(study, VariantStudy):
            raise UnsupportedOperationOnThisStudyType(study_id, "move", "raw")

        studies_to_move = [study, *self._get_variant_descendants(study.id)]
        assert_permission_on_studies(studies_to_move, StudyPermissionType.WRITE)

        directory_id = self.directory_service.get_directory_by_path(folder_dest) if folder_dest else None

        for study_to_move in studies_to_move:
            self._apply_study_move(study_to_move, folder_dest, directory_id)

    def _get_variant_descendants(self, study_id: str) -> list[VariantStudy]:
        return self.storage_service.variant_study_service.repository.get_all_descendants(study_id)

    def _apply_study_move(self, study: Study, folder_dest: str, directory_id: str | None) -> None:
        study.folder = folder_dest.rstrip("/") + f"/{study.id}" if folder_dest else None
        study.directory_id = directory_id

        self.repository.save(study)
        notify_study_edition(self.event_bus, study)

    def export_study(
        self,
        uuid: str,
        outputs: bool = True,
        archive_format: ArchiveFormat = ArchiveFormat.ZIP,
    ) -> FileDownloadTaskDTO:
        """
        Export study to a zip file.
        Args:
            uuid: study id
            outputs: integrate output folder in zip file
            archive_format: allow to choose between compression format

        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)

        logger.info("Exporting study %s", uuid)
        export_name = f"Study {study.name} ({uuid}) export"

        export_file_download = self.file_transfer_manager.request_download(
            f"{study.name}-{uuid}{archive_format}", export_name
        )
        export_path = Path(export_file_download.path)
        export_id = export_file_download.id

        def export_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                target_study = self.get_study(uuid)
                self._do_export_study(target_study, export_path, outputs, archive_format)
                self.file_transfer_manager.set_ready(export_id)
                return TaskResult(success=True, message=f"Study {uuid} successfully exported")
            except Exception as e:
                self.file_transfer_manager.fail(export_id, str(e))
                raise e

        task_id = self.task_service.add_task(
            export_task,
            export_name,
            task_type=TaskType.EXPORT,
            ref_id=study.id,
            progress=None,
            custom_event_messages=None,
        )

        return FileDownloadTaskDTO(file=export_file_download.to_dto(), task=task_id)

    def _do_export_study(self, metadata: Study, target: Path, outputs: bool, archive_format: ArchiveFormat) -> Path:
        """
        Export and compress the study to an archive file.

        Args:
            metadata: Study metadata object.
            target: Path of the file to export to.
            outputs: Flag to indicate whether to include the output folder inside the exportation.
            archive_format:

        Returns:
            Path to the archive file containing the study files compressed inside.
        """
        study_name = metadata.name
        with tempfile.TemporaryDirectory(dir=self.config.storage.tmp_dir) as tmpdir:
            logger.info(f"Exporting study {metadata.id} to temporary path {tmpdir}")
            tmp_study_path = Path(tmpdir) / "tmp_copy"
            self.storage_service.get_storage(metadata).export_study_flat(metadata, tmp_study_path)
            if outputs:
                outputs_access = self._get_outputs_access()
                for output_metadata in outputs_access.list_outputs(metadata.id):
                    self._get_outputs_access().write_output_to_dir(
                        metadata.id, output_metadata.id, tmp_study_path / "output"
                    )
            stopwatch = StopWatch()
            archive_dir(tmp_study_path, target, archive_format=archive_format)
            logger.info(f"Study {study_name} exported ({target.suffix} format) in {stopwatch}s")
        return target

    def export_study_flat(
        self,
        uuid: str,
        dest: Path,
        output_list: list[str] | None = None,
    ) -> None:
        logger.info(f"Flat exporting study {uuid}")
        study = self.get_study(uuid)
        self.assert_study_unarchived(study)

        self.storage_service.get_storage(study).export_study_flat(study, dest)
        if output_list:
            for output_id in output_list:
                self._get_outputs_access().write_output_to_dir(study.id, output_id, dest / "output")

    @staticmethod
    def _prefetch_study_info(study: Study) -> Any:
        # This prefetches the workspace because it is lazy-loaded and the object is deleted
        # before using the workspace attribute in raw study deletion.
        # See https://github.com/AntaresSimulatorTeam/AntaREST/issues/606
        if isinstance(study, RawStudy):
            _ = study.workspace
            return study.to_enhanced_json_summary()
        return study.to_json_summary()

    @staticmethod
    def _validate_children_deletion(
        study: Study, allow_children_deletion: bool, variant_service: VariantStudyService
    ) -> None:
        """Validate that study can be deleted when it has variant children."""
        if variant_service.has_children(study) and not allow_children_deletion:
            raise StudyDeletionNotAllowed(study.id, "Study has variant children")

    def _await_generation_tasks(self, studies: Iterable[Study], timeout: int = 600) -> None:
        """Wait for any pending generation tasks on variant studies."""
        generation_tasks = [
            s.generation_task for s in studies if isinstance(s, VariantStudy) and s.generation_task is not None
        ]
        for task_id in generation_tasks:
            self.task_service.await_task(task_id, timeout)

    def _notify_study_deleted(self, study: Study, study_info: Any) -> None:
        """Push deletion event, log the action, and run deletion callbacks."""
        self.event_bus.push(
            Event(
                type=EventType.STUDY_DELETED,
                payload=study_info,
                permissions=PermissionInfo.from_study(study),
            )
        )
        logger.info("study %s deleted by user %s", study.id, get_user_id())
        self._on_study_delete(uuid=study.id)

    def delete_study(self, uuid: str, children: bool) -> None:
        """
        Delete study and all its children

        Args:
            uuid: study uuid
            children: delete children or not
        """
        self.delete_studies([uuid], with_variants=children)

    def delete_studies(self, study_ids: list[str], with_variants: bool) -> None:
        """
        Delete multiple studies in batch.

        Args:
            study_ids: List of study UUIDs to delete
            with_variants: Whether to delete variant studies as well

        Raises:
            StudyNotFoundError: If any study is not found
            UserHasNotPermissionError: If user lacks permission for any study
            StudyDeletionNotAllowed: If a study has variants and with_variants=False
            HTTPException(BAD_REQUEST): If study_ids is empty or exceeds MAX_BATCH_DELETE_SIZE
        """
        if not study_ids:
            raise HTTPException(
                status_code=http.HTTPStatus.BAD_REQUEST,
                detail="study_ids list cannot be empty",
            )

        if len(study_ids) > MAX_BATCH_DELETE_SIZE:
            raise HTTPException(
                status_code=http.HTTPStatus.BAD_REQUEST,
                detail=f"Cannot delete more than {MAX_BATCH_DELETE_SIZE} studies at once. Got {len(study_ids)} studies.",
            )

        logger.warning(
            "Batch delete requested for %d studies (with_variants=%s)",
            len(study_ids),
            with_variants,
        )

        variant_service = self.storage_service.variant_study_service

        studies_to_check = []
        for study_id in study_ids:
            study = self.get_study(study_id)
            assert_permission(study, StudyPermissionType.WRITE)
            studies_to_check.append(study)

        studies_to_delete: dict[str, Study] = {}
        study_infos: dict[str, Any] = {}

        for study in studies_to_check:
            if study.id in studies_to_delete:
                continue

            # Ensures we're allowed to delete the studies
            if not self.config.storage.allow_deletion and not is_managed(study):
                raise StudyDeletionNotAllowed(study.id)

            self._validate_children_deletion(study, with_variants, variant_service)

            if variant_service.has_children(study):

                def collect_study(s: Study) -> None:
                    assert_permission(s, StudyPermissionType.WRITE)
                    study_infos[s.id] = self._prefetch_study_info(s)
                    studies_to_delete[s.id] = s

                variant_service.walk_children(
                    study.id,
                    collect_study,
                    bottom_first=True,
                    include_parent=True,
                )
            else:
                study_infos[study.id] = self._prefetch_study_info(study)
                studies_to_delete[study.id] = study

        self._await_generation_tasks(studies_to_delete.values())
        for study in studies_to_delete.values():
            for output in self._get_outputs_access().list_outputs(study.id):
                self._get_outputs_access().delete_output(study.id, output.id)
        self.repository.delete(*studies_to_delete.keys())

        for study in studies_to_delete.values():
            self.storage_service.get_storage(study).delete_from_filesystem(study)
            self._notify_study_deleted(study, study_infos[study.id])

    def import_study(self, stream: BinaryIO, group_ids: list[str], directory: str, storage_mode: StorageMode) -> str:
        """
        Import a compressed study.

        Args:
            stream: binary content of the study compressed in ZIP or 7z format.
            group_ids: group to attach to study
            directory: Directory path where the study will be imported (e.g., 'project/subfolder').
            storage_mode: How the study will be stored inside the app ('filesystem' or 'database').

        Returns:
            New study UUID.

        Raises:
            BadArchiveContent: If the archive is corrupted or in an unknown format.
            UserHasNotPermissionError: If the user doesn't have permission for the specified groups.
        """
        owner, groups = self._validate_and_prepare_permissions(group_ids)

        sid = str(uuid4())
        path = str(self.config.get_workspace_path() / sid)
        study = RawStudy(
            id=sid,
            workspace=DEFAULT_WORKSPACE_NAME,
            path=path if storage_mode == StorageMode.FILESYSTEM else None,
            editor=self.get_user_name(),
            public_mode=PublicMode.NONE if group_ids else PublicMode.READ,
            owner=owner,
            groups=groups,
            storage_mode=storage_mode,
        )

        # We use a tmp dir inside the studies' workspace to ensure we use the same fs partition.
        # This way, we're able to move resources efficicently instead of copying them.
        with tempfile.TemporaryDirectory(dir=self.config.get_workspace_path()) as tmpdir:
            dst_path = Path(tmpdir)

            try:
                # First, extract the source inside the temporary directory
                extract_data_to_dir(dst_path, stream, self.config.storage.tmp_dir)

                # Imports the inputs
                study = self.storage_service.raw_study_service.import_study(study, dst_path)

                # Save the Study in DB (needed to import the outputs)
                study.directory_id = self.directory_service.get_directory_by_path(directory)
                study.updated_at = current_time()
                self._save_study(study)

                # Imports the outputs
                self._get_outputs_access().import_outputs(dst_path / "output", sid)

            except Exception as e:
                # Remove the study from DB
                db.session.rollback()
                self.repository.delete(study.id)
                raise StudyImportFailed(sid, reason=str(e))

        notify_study_creation(self.event_bus, study)

        logger.info("study %s imported by user %s", study.id, get_user_id())
        return study.id

    def _create_edit_study_command(
        self, tree_node: INode[JSON, SUB_JSON, JSON], url: str, data: SUB_JSON, study_version: StudyVersion
    ) -> ICommand:
        """
        Create correct command to edit study
        Args:
            tree_node: target node of the command
            url: data path to reach
            data: new data to replace

        Returns: ICommand that replaces the data

        """

        context = self.storage_service.variant_study_service.command_factory.command_context

        if isinstance(tree_node, IniFileNode):
            assert not isinstance(data, (bytes, list))
            return UpdateConfig(target=url, data=data, command_context=context, study_version=study_version)
        elif isinstance(tree_node, InputSeriesMatrix):
            return build_replace_matrix_command(data, url, context, study_version)
        elif isinstance(tree_node, RawFileNode):
            if url.split("/")[-1] == "comments":
                if isinstance(data, bytes):
                    data = data.decode("utf-8")
                assert isinstance(data, str)
                return ReplaceComments(comments=data, command_context=context, study_version=study_version)
            elif isinstance(data, bytes):
                return UpdateRawFile(
                    target=url,
                    b64Data=base64.b64encode(data).decode("utf-8"),
                    command_context=context,
                    study_version=study_version,
                )
        raise NotImplementedError()

    def _create_replace_user_resource_command(
        self, version: StudyVersion, data: SUB_JSON, file_relpath: PurePosixPath
    ) -> ICommand:
        # We should make sure the path is located inside the user folder. Otherwise, we raise an Exception
        user_path = _get_path_inside_user_folder(str(file_relpath), ResourceCreationNotAllowed)
        # Save the content inside the blob service and create the command.
        content = data or b""
        assert isinstance(content, bytes)
        context = self.storage_service.variant_study_service.command_factory.command_context
        blob_id = context.blob_service.save(content)
        args = {"path": user_path, "resource_type": ResourceType.FILE, "blob_id": blob_id}
        command_data = UserResourceDataCreation.model_validate(args)
        return ReplaceUserResource(data=command_data, command_context=context, study_version=version)

    def _edit_study_using_command(self, study: Study, url: str, data: SUB_JSON) -> list[ICommand]:
        """
        Replace data on disk with new, using variant commands.

        In addition to regular configuration changes, this function also allows the end user
        to store files on disk, in the "user" directory of the study (without using variant commands).

        Args:
            study: study
            url: data path to reach
            data: new data to replace
        """
        file_study = self.get_file_study(study)
        version = file_study.config.version

        command: ICommand
        file_relpath = PurePosixPath(url.strip().strip("/"))

        try:
            # A ChildNotFoundError is raised if the file does not exist.
            tree_node = file_study.tree.get_node(list(file_relpath.parts))
            # A ResourceCreationNotAllowed is raised if the path isn't located inside the user folder
            _get_path_inside_user_folder(str(file_relpath), ResourceCreationNotAllowed)
            # We're modifying an existing resource inside the user folder.
            command = self._create_replace_user_resource_command(version, data, file_relpath)

        except ChildNotFoundError:
            # We're creating a resource
            command = self._create_replace_user_resource_command(version, data, file_relpath)

        except ResourceCreationNotAllowed:
            # We're modifying an existing resource outside the user folder
            command = self._create_edit_study_command(tree_node, url, data, version)

        commands = [command]
        self.get_study_interface(study).add_commands(commands)
        return commands  # for testing purpose

    def apply_commands(self, uuid: str, commands: list[CommandDTO]) -> None:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)

        parsed_commands: list[ICommand] = []
        for command in commands:
            parsed_commands.extend(self.storage_service.variant_study_service.command_factory.to_command(command))
        self.get_study_interface(study).add_commands(parsed_commands)

        logger.info("Study %s updated by user %s", uuid, get_user_id())
        return None

    def edit_study(self, uuid: str, url: str, new: SUB_JSON) -> JSON:
        """
        Replace data inside study.

        Args:
            uuid: study id
            url: path data target in study
            new: new data to replace

        Returns: new data replaced
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)

        # We need to handle matrices differently if our study is stored in DB
        if study.storage_mode == StorageMode.DATABASE:
            # Different commands need to be applied according to the given path
            study_version = StudyVersion.parse(study.version)
            command: ICommand

            try:
                _get_path_inside_user_folder(url, ResourceCreationNotAllowed)
                file_relpath = PurePosixPath(url.strip().strip("/"))
                command = self._create_replace_user_resource_command(study_version, new, file_relpath)

            except ResourceCreationNotAllowed:
                # The url does not point towards a user resource, we use the `ReplaceMatrix` command
                context = self.storage_service.variant_study_service.command_factory.command_context
                command = build_replace_matrix_command(new, url, context, study_version)

            self.get_study_interface(study).add_commands([command])

        else:
            self._edit_study_using_command(study=study, url=url.strip().strip("/"), data=new)

        logger.info("data %s on study %s updated by user %s", url, uuid, get_user_id())
        return cast(JSON, new)

    def change_owner(self, study_id: str, owner_id: int) -> None:
        """
        Change study owner
        Args:
            study_id: study uuid
            owner_id: new owner id

        Returns:

        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.MANAGE_PERMISSIONS)
        self.assert_study_unarchived(study)

        new_owner = self.user_service.get_user(owner_id)
        if not new_owner:
            logger.error("user %d not found by user %s", id, get_user_id())
            raise UserNotFoundError()

        study.owner = new_owner
        self.repository.save(study)
        notify_study_edition(self.event_bus, study)

        self.get_study_interface(study).update_study_metadata(StudyMetadataUpdate(author=new_owner.name or ""))

        logger.info("user %s change study %s owner to %d", get_user_id(), study_id, owner_id)

    def add_group(self, study_id: str, group_id: str) -> None:
        """
        Attach new group on study.

        Args:
            study_id: study uuid
            group_id: group id to attach

        Returns:

        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.MANAGE_PERMISSIONS)
        group = self.user_service.get_group(group_id)
        if group not in study.groups:
            study.groups = study.groups + [group]
        self.repository.save(study)
        notify_study_edition(self.event_bus, study)

        logger.info(
            "adding group %s to study %s by user %s",
            group_id,
            study_id,
            get_user_id(),
        )

    def remove_group(self, study_id: str, group_id: str) -> None:
        """
        Detach group on study
        Args:
            study_id: study uuid
            group_id: group to detach

        Returns:

        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.MANAGE_PERMISSIONS)
        study.groups = [group for group in study.groups if group.id != group_id]
        self.repository.save(study)
        notify_study_edition(self.event_bus, study)

        logger.info(
            "removing group %s to study %s by user %s",
            group_id,
            study_id,
            get_user_id(),
        )

    def set_public_mode(self, study_id: str, mode: PublicMode) -> None:
        """
        Update public mode permission on study
        Args:
            study_id: study uuid
            mode: new public permission

        Returns:

        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.MANAGE_PERMISSIONS)
        study.public_mode = mode
        self.repository.save(study)
        notify_study_edition(self.event_bus, study)
        logger.info("updated public mode of study %s by user %s", study_id, get_user_id())

    def get_all_areas_info(
        self,
        uuid: str,
    ) -> list[AreaInfo]:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        return self.area_manager.get_all_areas_info(study_interface)

    def get_all_areas_ui_info(
        self,
        uuid: str,
    ) -> dict[str, AreaUIData]:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        return self.area_manager.get_all_areas_ui_info(study_interface)

    def get_all_links(
        self,
        uuid: str,
    ) -> list[Link]:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        return self.links_manager.get_all_links(self.get_study_interface(study))

    def create_area(
        self,
        uuid: str,
        area_creation_dto: AreaCreation,
    ) -> AreaInfo:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        new_area = self.area_manager.create_area(self.get_study_interface(study), area_creation_dto)
        notify_study_map_edition(self.event_bus, study)
        return new_area

    def create_link(
        self,
        uuid: str,
        link_creation_dto: Link,
    ) -> Link:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        new_link = self.links_manager.create_link(self.get_study_interface(study), link_creation_dto)
        notify_study_map_edition(self.event_bus, study)
        return new_link

    def update_link(
        self,
        uuid: str,
        area_from: str,
        area_to: str,
        link_update_dto: LinkUpdate,
    ) -> Link:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        updated_link = self.links_manager.update_link(
            self.get_study_interface(study), area_from, area_to, link_update_dto
        )
        notify_study_map_edition(self.event_bus, study)
        return updated_link

    def update_area_ui(
        self,
        uuid: str,
        area_id: str,
        area_ui: AreaUIUpdate,
        layer: str,
    ) -> None:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        self.area_manager.update_area_ui(self.get_study_interface(study), area_id, area_ui, layer)
        notify_study_map_edition(self.event_bus, study)

    def delete_area(self, uuid: str, area_id: str) -> None:
        """
        Delete area from study if it is not referenced by a binding constraint,
        otherwise raise an HTTP 403 Forbidden error.

        Args:
            uuid: The study ID.
            area_id: The area ID to delete.

        Raises:
            ReferencedObjectDeletionNotAllowed: If the area is referenced by a binding constraint.
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        study_interface = self.get_study_interface(study)
        self.assert_study_unarchived(study)
        # Checks the area is not referenced in any constraint
        referencing_binding_constraints = self.binding_constraint_manager.get_binding_constraints(
            study_interface, ConstraintFilters(area_name=area_id)
        )
        if referencing_binding_constraints:
            binding_ids = [bc.id for bc in referencing_binding_constraints]
            raise ReferencedObjectDeletionNotAllowed(area_id, binding_ids, object_type="Area")

        # Delete the area
        self.area_manager.delete_area(study_interface, area_id)
        notify_study_map_edition(self.event_bus, study)

    def delete_link(
        self,
        uuid: str,
        area_from: str,
        area_to: str,
    ) -> None:
        """
        Delete link from study if it is not referenced by a binding constraint,
        otherwise raise an HTTP 403 Forbidden error.

        Args:
            uuid: The study ID.
            area_from: The area from which the link starts.
            area_to: The area to which the link ends.

        Raises:
            ReferencedObjectDeletionNotAllowed: If the link is referenced by a binding constraint.
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        link_id = LinkTerm(area1=area_from, area2=area_to).generate_id()
        referencing_binding_constraints = self.binding_constraint_manager.get_binding_constraints(
            study_interface, ConstraintFilters(link_id=link_id)
        )
        if referencing_binding_constraints:
            binding_ids = [bc.id for bc in referencing_binding_constraints]
            raise ReferencedObjectDeletionNotAllowed(link_id, binding_ids, object_type="Link")
        self.links_manager.delete_link(study_interface, area_from, area_to)
        notify_study_map_edition(self.event_bus, study)

    def archive(
        self,
        uuid: str,
        last_access_before: datetime | None = None,
    ) -> str:
        logger.info(f"Archiving study {uuid}")
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)

        self.assert_study_unarchived(study)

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
                study_to_archive = clone_raw_study(assert_raw(self.get_study(uuid)))
                last_activity = get_last_activity(study_to_archive)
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

            for output in self._get_outputs_access().list_outputs(study_to_archive.id):
                if not output.in_study and not output.archived:
                    self._get_outputs_access().archive_output(study_to_archive.id, output.id)

            self.storage_service.raw_study_service.archive(study_to_archive)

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

        self.storage_service.variant_study_service.walk_children(variant.id, collect_variant, bottom_first=True)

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
            if self.get_study(variant_id).archived:
                return

        # As for raw studies, the outputs stored in the directory of the study are archived with it.
        # The other ones must be scheduled for archiving before the study is marked as archived.
        outputs_access = self._get_outputs_access()
        for output in outputs_access.list_outputs(variant_id):
            if not output.in_study and not output.archived:
                with contextlib.suppress(TaskAlreadyRunning):
                    outputs_access.archive_output(variant_id, output.id)

        with db():
            variant = self.get_study(variant_id)
            if not isinstance(variant, VariantStudy):
                raise UnsupportedOperationOnThisStudyType(variant_id, "archive", "variant")
            self.storage_service.variant_study_service.archive(variant)
            notify_study_edition(self.event_bus, variant)

    def unarchive(self, uuid: str) -> str:
        study = self.get_study(uuid)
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
                study_to_unarchive = clone_raw_study(assert_raw(self.get_study(uuid)))

            self.storage_service.raw_study_service.unarchive(study_to_unarchive)

            with db():
                study_db = self.repository.get(uuid)
                if study_db is None:
                    raise StudyNotFoundError(uuid)
                study_db.archived = False
                study_db.last_access = current_time()
                self.repository.save(study_db)
                remove_from_cache(cache=self.cache_service, root_id=uuid)
                self.disk_space_repository.invalidate(study_db.id)
                self._get_outputs_access().on_study_unarchived(uuid)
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
        root, lineage = self.storage_service.variant_study_service.repository.get_study_lineage(variant.id)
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
        variant = self.get_study(variant_id)
        if not isinstance(variant, VariantStudy):
            raise UnsupportedOperationOnThisStudyType(variant_id, "unarchive", "variant")
        self.storage_service.variant_study_service.unarchive(variant)
        self._get_outputs_access().on_study_unarchived(variant_id)
        notify_study_edition(self.event_bus, variant)

    def _get_descendants(self, study_id: str) -> list[VariantStudy]:
        """Returns all the variants derived from the study, parents first."""
        descendants: list[VariantStudy] = []
        for child in self.storage_service.variant_study_service.get_children(study_id):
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
        outputs_access = self._get_outputs_access()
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

    def repair_study(self, uuid: str, repair_request: StudyRepairRequest) -> str:
        study = self.get_study(uuid)
        if StudyRepairType.ARCHIVE_CONSISTENCY in repair_request.repairs and not isinstance(study, RawStudy):
            raise UnsupportedOperationOnThisStudyType(study.id, "repair", "raw")

        def repair_task(notifier: ITaskNotifier) -> TaskResult:
            report = self._run_study_repairs(uuid, repair_request, notifier)
            message = (
                f"Study repair completed with {len(report.issues)} issue(s) "
                f"and {len(report.applied_actions)} action(s) applied"
            )
            return TaskResult(success=True, message=message, return_value=report.model_dump_json())

        return self.task_service.add_task(
            repair_task,
            f"Repair study {study.name} ({uuid})",
            task_type=TaskType.REPAIR_STUDY,
            ref_id=uuid,
            progress=None,
            custom_event_messages=None,
        )

    def _run_study_repairs(
        self,
        uuid: str,
        repair_request: StudyRepairRequest,
        notifier: ITaskNotifier,
    ) -> StudyRepairReport:
        report = StudyRepairReport(study_id=uuid, dry_run=repair_request.dry_run)

        if StudyRepairType.ARCHIVE_CONSISTENCY in repair_request.repairs:
            self._repair_archive_consistency(uuid, repair_request.dry_run, report, notifier)

        return report

    def _repair_archive_consistency(
        self,
        uuid: str,
        dry_run: bool,
        report: StudyRepairReport,
        notifier: ITaskNotifier,
    ) -> None:
        logger.info("Checking archive consistency for study '%s'", uuid)
        notifier.notify_message(f"Checking archive consistency for study '{uuid}'")

        with db():
            study = clone_raw_study(assert_raw(self.get_study(uuid)))

        archive_exists = False
        with contextlib.suppress(FileNotFoundError):
            archive_exists = self.storage_service.raw_study_service.find_archive_path(study).is_file()

        study_exists = study.path is not None and Path(study.path).joinpath("study.antares").is_file()
        state = get_archive_consistency_state(
            archived_in_db=study.archived,
            archive_exists=archive_exists,
            study_exists=study_exists,
        )
        logger.info(
            "Archive consistency state for study '%s': %s (archive_exists=%s, study_exists=%s, archived_in_db=%s)",
            uuid,
            state,
            archive_exists,
            study_exists,
            study.archived,
        )

        if state in {
            ArchiveConsistencyState.CONSISTENT_ARCHIVED,
            ArchiveConsistencyState.CONSISTENT_UNARCHIVED,
        }:
            return

        repair_specs = {
            ArchiveConsistencyState.DB_UNARCHIVED_ONLY_ARCHIVE: ArchiveConsistencyRepairSpec(
                action_code="set_archived_true",
                action_description="Mark the study as archived in database",
                target_archived=True,
                issue_message="Database says the study is unarchived but only the archive exists on disk",
            ),
            ArchiveConsistencyState.DB_ARCHIVED_ONLY_STUDY: ArchiveConsistencyRepairSpec(
                action_code="set_archived_false",
                action_description="Mark the study as unarchived in database",
                target_archived=False,
                issue_message="Database says the study is archived but only the study directory exists on disk",
            ),
        }
        repair_spec = repair_specs.get(state)
        if repair_spec is not None:
            self._apply_archive_consistency_repair(
                uuid=uuid,
                dry_run=dry_run,
                report=report,
                notifier=notifier,
                repair_spec=repair_spec,
            )
            return

        if state == ArchiveConsistencyState.AMBIGUOUS:
            report.issues.append(
                StudyRepairIssue(
                    code="archive_consistency_ambiguous",
                    severity=StudyRepairSeverity.ERROR,
                    message="Both the archive and the study directory exist on disk",
                )
            )
            report.warnings.append("Ambiguous state: no automatic repair was applied")
            return

        report.issues.append(
            StudyRepairIssue(
                code="archive_consistency_missing_data",
                severity=StudyRepairSeverity.ERROR,
                message="Neither the archive nor the study directory exist on disk",
            )
        )
        report.warnings.append("Irrecoverable automatically: no automatic repair was applied")

    def _apply_archive_consistency_repair(
        self,
        uuid: str,
        dry_run: bool,
        report: StudyRepairReport,
        notifier: ITaskNotifier,
        repair_spec: ArchiveConsistencyRepairSpec,
    ) -> None:
        proposed_action = StudyRepairAction(
            code=repair_spec.action_code,
            description=repair_spec.action_description,
            details={"archived": repair_spec.target_archived},
        )
        report.issues.append(
            StudyRepairIssue(
                code="archive_consistency_db_fs_mismatch",
                severity=StudyRepairSeverity.ERROR,
                message=repair_spec.issue_message,
            )
        )
        report.proposed_actions.append(proposed_action)
        if dry_run:
            logger.info(
                "Dry-run: would apply action '%s' on study '%s' (archived=%s)",
                repair_spec.action_code,
                uuid,
                repair_spec.target_archived,
            )
        else:
            logger.info(
                "Applying action '%s' on study '%s' (archived=%s)",
                repair_spec.action_code,
                uuid,
                repair_spec.target_archived,
            )
            self._set_study_archived_state(uuid, archived=repair_spec.target_archived)
            report.applied_actions.append(
                StudyRepairAction(
                    code=repair_spec.action_code,
                    description=repair_spec.action_description,
                    details={"archived": repair_spec.target_archived},
                )
            )
            notifier.notify_message(f"Marked study '{uuid}' as archived={repair_spec.target_archived} in database")

    def _set_study_archived_state(self, uuid: str, archived: bool) -> None:
        with db():
            study_db = self.repository.get(uuid)
            if study_db is None:
                raise StudyNotFoundError(uuid)
            raw_study_db = assert_raw(study_db)
            raw_study_db.archived = archived
            self.repository.save(raw_study_db)
            remove_from_cache(cache=self.cache_service, root_id=uuid)

    def repair_studies(self, repair_request: GlobalStudyRepairRequest) -> GlobalStudyRepairReport:
        report = GlobalStudyRepairReport(dry_run=repair_request.dry_run)
        if GlobalStudyRepairType.ORPHAN_ARCHIVES in repair_request.repairs:
            self._repair_orphan_archives(repair_request.dry_run, report)
        return report

    def _repair_orphan_archives(self, dry_run: bool, report: GlobalStudyRepairReport) -> None:
        # Scan the disk first: an archive is always written after its study row.
        scan = self.storage_service.raw_study_service.list_study_archives()
        existing_ids = self.repository.get_all_ids()

        for entry in scan.unexpected_entries:
            report.warnings.append(f"Unexpected entry ignored in archive directory: {entry.name}")

        for archive in scan.archives:
            if archive.study_id in existing_ids:
                continue
            details = {"file": archive.path.name}
            action = StudyRepairAction(
                code="delete_orphan_archive",
                description="Delete the orphan archive file",
                details=details,
            )
            report.issues.append(
                StudyRepairIssue(
                    code="orphan_archive",
                    severity=StudyRepairSeverity.WARNING,
                    message="Archive file has no matching study in database",
                    details=details,
                )
            )
            report.proposed_actions.append(action)
            if dry_run:
                continue
            try:
                archive.path.unlink(missing_ok=True)
            except OSError as e:
                logger.error("Failed to delete orphan archive '%s'", archive.path.name, exc_info=e)
                report.issues.append(
                    StudyRepairIssue(
                        code="orphan_archive_deletion_failed",
                        severity=StudyRepairSeverity.ERROR,
                        message=str(e),
                        details=details,
                    )
                )
                continue
            logger.info("Deleted orphan archive '%s'", archive.path.name)
            report.applied_actions.append(action)

    def _validate_and_prepare_permissions(self, group_ids: Sequence[str]) -> tuple[Any, list[Group]]:
        """
        Validate that the current user has permissions for the specified groups.

        Args:
            group_ids: The list of group IDs to validate.

        Returns:
            A tuple containing:
            - The owner (User) from the database
            - The list of validated Group objects

        Raises:
            UserHasNotPermissionError:
                If the owner is not specified, has invalid authentication,
                or does not have permission for any of the specified group IDs.
        """
        current_user = get_current_user()
        if not current_user:
            raise UserHasNotPermissionError("owner is not specified or has invalid authentication")

        owner = self.user_service.get_user(current_user.impersonator)

        groups: list[Group] = []
        for gid in group_ids:
            owned_groups = (g for g in current_user.groups if g.id == gid)
            jwt_group: JWTGroup | None = next(owned_groups, None)
            if jwt_group is None or jwt_group.role is None:
                raise UserHasNotPermissionError(f"Permission denied for group ID: {gid}")
            groups.append(Group(id=jwt_group.id, name=jwt_group.name))

        return owner, groups

    def _save_study(
        self,
        study: Study,
    ) -> None:
        """
        Save a study to the database.

        This function is responsible for saving a study to the repository.
        The study's owner and groups should already be set before calling this method.

        Args:
            study: The study to be saved.
        """
        if isinstance(study, RawStudy):
            study.content_status = StudyContentStatus.VALID

        self.repository.save(study)

    def get_study(self, uuid: str) -> Study:
        """
        Get study information
        Args:
            uuid: study uuid

        Returns: study information

        """

        study = self.repository.get(uuid)
        if not study:
            sanitized = str(escape(uuid))
            logger.warning(
                "Study %s not found in metadata db",
                sanitized,
            )
            raise StudyNotFoundError(uuid)
        return study

    def assert_study_unarchived(self, study: Study, raise_exception: bool = True) -> bool:
        if study.archived and raise_exception:
            raise UnsupportedOperationOnArchivedStudy(study.id)
        return not study.archived

    # noinspection PyUnusedLocal
    @staticmethod
    def get_studies_versions() -> list[str]:
        return [str(v) for v in sorted(STUDY_REFERENCE_TEMPLATES)]

    def create_xpansion_configuration(
        self,
        uuid: str,
    ) -> None:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        self.xpansion_manager.create_xpansion_configuration(study_interface)

    def delete_xpansion_configuration(self, uuid: str) -> None:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        self.xpansion_manager.delete_xpansion_configuration(study_interface)

    def get_xpansion_settings(self, uuid: str) -> XpansionSettings:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.get_xpansion_settings(study_interface)

    def update_xpansion_settings(self, uuid: str, xpansion_settings_dto: XpansionSettingsUpdate) -> XpansionSettings:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.update_xpansion_settings(study_interface, xpansion_settings_dto)

    def add_candidate(
        self,
        uuid: str,
        xpansion_candidate: XpansionCandidateCreation,
    ) -> XpansionCandidate:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.add_candidate(study_interface, xpansion_candidate)

    def get_candidate(self, uuid: str, candidate_name: str) -> XpansionCandidate:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.get_candidate(study_interface, candidate_name)

    def get_candidates(self, uuid: str) -> list[XpansionCandidate]:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.get_candidates(study_interface)

    def replace_xpansion_candidate(
        self,
        uuid: str,
        candidate_name: str,
        xpansion_candidate: XpansionCandidateCreation,
    ) -> XpansionCandidate:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.replace_candidate(study_interface, candidate_name, xpansion_candidate)

    def delete_xpansion_candidate(self, uuid: str, candidate_name: str) -> None:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        self.xpansion_manager.delete_candidate(study_interface, candidate_name)

    def update_xpansion_constraints_settings(self, uuid: str, constraints_file_name: str) -> XpansionSettings:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        return self.xpansion_manager.update_xpansion_constraints_settings(study_interface, constraints_file_name)

    def update_matrix(self, uuid: str, path: str, matrix_edit_instruction: list[MatrixEditInstruction]) -> None:
        """
        Updates a matrix in a study based on the provided edit instructions.

        Args:
            uuid: The UUID of the study.
            path: The path of the matrix to update.
            matrix_edit_instruction: A list of edit instructions to be applied to the matrix.

        Raises:
            BadEditInstructionException: If an error occurs while updating the matrix.

        Permissions:
            - User must have WRITE permission on the study.
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)
        study_interface = self.get_study_interface(study)
        try:
            self.matrix_manager.update_matrix(study_interface, path, matrix_edit_instruction)
        except MatrixManagerError as exc:
            raise BadEditInstructionException(str(exc)) from exc

    def generate_timeseries(self, study: Study, outage_details: bool) -> str:
        task_name = f"Generating thermal timeseries for study {study.name} ({study.id})"
        study_tasks = self.task_service.list_tasks(
            TaskListFilter(
                ref_id=study.id,
                type=[TaskType.THERMAL_CLUSTER_SERIES_GENERATION],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
            )
        )
        if len(study_tasks) > 0:
            raise TaskAlreadyRunning()

        thermal_cluster_timeseries_generation_task = ThermalClusterTimeSeriesGeneratorTask(
            study.id,
            repository=self.repository,
            storage_service=self.storage_service,
            event_bus=self.event_bus,
            study_interface_supplier=self.get_study_interface,
            thermal_outage_details=outage_details,
        )

        return self.task_service.add_task(
            thermal_cluster_timeseries_generation_task,
            task_name,
            task_type=TaskType.THERMAL_CLUSTER_SERIES_GENERATION,
            ref_id=study.id,
            progress=0,
            custom_event_messages=None,
        )

    def upgrade_study(self, study_id: str, target_version: str) -> str:
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.WRITE)
        self.assert_study_unarchived(study)

        # The upgrade of a study variant requires the use of a command specifically dedicated to the upgrade.
        # However, such a command does not currently exist. Moreover, upgrading a study (whether raw or variant)
        # directly impacts its descendants, as it would necessitate upgrading all of them.
        # It’s uncertain whether this would be an acceptable behavior.
        # For this reason, upgrading a study is not possible if the study is a variant or if it has descendants.

        # First check if the study is a variant study, if so throw an error
        if isinstance(study, VariantStudy):
            raise StudyVariantUpgradeError(True)
        # If the study is a parent raw study and has variants, throw an error
        elif self.repository.has_children(study_id):
            raise StudyVariantUpgradeError(False)

        # Checks versions coherence before launching the task
        study_version = StudyVersion.parse(study.version)
        if target_version:
            parsed_target_version = StudyVersion.parse(target_version)
            check_versions_coherence(study_version, parsed_target_version)
        else:
            parsed_target_version = find_next_version(study_version)

        task_name = f"Upgrade study {study.name} ({study.id}) to version {parsed_target_version}"
        study_tasks = self.task_service.list_tasks(
            TaskListFilter(
                ref_id=study_id,
                type=[TaskType.UPGRADE_STUDY],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
            )
        )
        if len(study_tasks) > 0:
            raise TaskAlreadyRunning()

        study_upgrader_task = StudyUpgraderTask(
            study_id,
            parsed_target_version,
            repository=self.repository,
            storage_service=self.storage_service,
            cache_service=self.cache_service,
            event_bus=self.event_bus,
        )

        return self.task_service.add_task(
            study_upgrader_task,
            task_name,
            task_type=TaskType.UPGRADE_STUDY,
            ref_id=study.id,
            progress=None,
            custom_event_messages=None,
        )

    def invalidate_disk_space(self, study_id: str) -> None:
        """
        Flags the study so that its disk space is analyzed again.
        Must be called after any change on the study disk space that doesn't update the study `updated_at`.
        No permission check is done: it is meant to be called by internal services.
        """
        self.disk_space_repository.invalidate(study_id)

    def compute_disk_usage(self, uuid: str) -> int:
        """
        Calculates the size of the disk used to store the study if the user has permissions.

        The calculation of disk space concerns the entire study directory.
        In the case of a variant, the snapshot folder must be taken into account, as well as the outputs.

        Args:
            uuid: the study ID.

        Returns:
            Disk usage of the study in bytes.

        Raises:
            UserHasNotPermissionError: If the user does not have the READ permissions (HTTP status 403).
        """
        study = self.get_study(uuid=uuid)
        assert_permission(study, StudyPermissionType.READ)
        disk_usage = self.storage_service.raw_study_service.get_disk_usage(study)

        for output in self._get_outputs_access().list_outputs(study.id):
            disk_usage += self._get_outputs_access().get_disk_usage(study.id, output.id)
        return disk_usage

    def get_disk_usage(self, uuid: str) -> int:
        study_analysis = self.disk_space_repository.get(uuid)
        study = self.get_study(uuid=uuid)
        assert_permission(study, StudyPermissionType.READ)

        if not is_managed(study):
            return self.compute_disk_usage(uuid)

        elif study_analysis is None:
            disk_usage = self.compute_disk_usage(uuid)
            study_disk_analysis = StudyDiskSpaceAnalysis(
                study_id=uuid,
                disk_space_bytes=disk_usage,
                last_analysis_date=current_time(),
            )
            self.disk_space_repository.save(study_disk_analysis)
            return disk_usage

        # If the study analysis is present, return the already stored value
        return study_analysis.disk_space_bytes

    def get_matrix_with_index_and_header(
        self, *, study_id: str, path: str, with_index: bool, with_header: bool
    ) -> pd.DataFrame:
        """
        Retrieves a matrix from a study with the option to include the index and header.

        Args:
            study_id: The UUID of the study from which to retrieve the matrix.
            path: The relative path to the matrix within the study.
            with_index: A boolean indicating whether to include the index in the retrieved matrix.
            with_header: A boolean indicating whether to include the header in the retrieved matrix.

        Returns:
            A DataFrame representing the matrix.

        Raises:
            HTTPException: If the matrix does not exist or the user does not have the necessary permissions.
        """

        matrix_path = PurePosixPath(path)
        study = self.get_study(study_id)
        study_interface = self.get_study_interface(study)

        path_components = matrix_path.parts
        if not path_components or len(path_components) <= 2 or path_components[0] not in {"input", "output"}:
            raise IncorrectPathError(f"The provided path does not point to a valid matrix: '{path}'")

        # We need to differentiate input from output matrices
        if path_components[0] == "output":
            output_id = path_components[1]
            frequency = _infer_output_matrix_frequency(path_components[-1])
            pandas_df = self._get_outputs_access().get_output_matrix_as_dataframe(
                study_id, output_id, list(path_components[2:]), frequency
            )
            # Flatten the columns to fit with the old code
            pandas_df.columns = pd.Index(pandas_df.columns)

        else:
            pandas_df = _get_matrix_from_path(study_interface, matrix_path).to_pandas()

        if with_index:
            matrix_index = self.get_matrix_startdate(study_id, path)
            matrix_index.set_as_df_index(pandas_df)

        adjust_matrix_columns_index(
            pandas_df,
            path,
            with_index=with_index,
            with_header=with_header,
            study_version=study_interface.version,
        )

        return pandas_df

    def asserts_no_thermal_in_binding_constraints(self, study: Study, area_id: str, cluster_ids: Sequence[str]) -> None:
        """
        Check that no cluster is referenced in a binding constraint, otherwise raise an HTTP 403 Forbidden error.

        Args:
            study: input study for which an update is to be committed
            area_id: area ID to be checked
            cluster_ids: IDs of the thermal clusters to be checked

        Raises:
            ReferencedObjectDeletionNotAllowed: if a cluster is referenced in a binding constraint
        """

        study_interface = self.get_study_interface(study)
        for cluster_id in cluster_ids:
            ref_bcs = self.binding_constraint_manager.get_binding_constraints(
                study_interface, ConstraintFilters(cluster_id=f"{area_id}.{cluster_id}")
            )
            if ref_bcs:
                binding_ids = [bc.id for bc in ref_bcs]
                raise ReferencedObjectDeletionNotAllowed(cluster_id, binding_ids, object_type="Cluster")

    def delete_user_file_or_folder(self, study_id: str, path: str) -> None:
        """
        Deletes a file or a folder of the study.
        The data must be located inside the 'User' folder.
        Also, it can not be inside the 'expansion' folder.

        Args:
            study_id: UUID of the concerned study
            path: Path corresponding to the resource to be deleted

        Raises:
            ResourceDeletionNotAllowed: if the path does not comply with the above rules
        """
        args = {"path": _get_path_inside_user_folder(path, ResourceDeletionNotAllowed)}
        cmd_data = UserResourceDataRemoval(**args)
        self._alter_user_folder(study_id, cmd_data, RemoveUserResource, ResourceDeletionNotAllowed)

    def create_user_folder(self, study_id: str, path: str) -> None:
        """
        Creates a folder inside the study.
        The data must be located inside the 'User' folder.
        Also, it can not be inside the 'expansion' folder.

        Args:
            study_id: UUID of the concerned study
            path: Path corresponding to the resource to be deleted

        Raises:
            ResourceCreationNotAllowed: if the path does not comply with the above rules
        """
        args = {
            "path": _get_path_inside_user_folder(path, ResourceCreationNotAllowed),
            "resource_type": ResourceType.FOLDER,
        }
        command_data = UserResourceDataCreation.model_validate(args)
        self._alter_user_folder(study_id, command_data, ReplaceUserResource, ResourceCreationNotAllowed)

    def _alter_user_folder(
        self,
        study_id: str,
        command_data: UserResourceDataCreation | UserResourceDataRemoval,
        command_class: type[ReplaceUserResource | RemoveUserResource],
        exception_class: type[ResourceCreationNotAllowed | ResourceDeletionNotAllowed],
    ) -> None:
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.WRITE)

        args = {
            "data": command_data,
            "study_version": study.version,
            "command_context": self.storage_service.variant_study_service.command_factory.command_context,
        }
        command = command_class.model_validate(args)
        try:
            self.get_study_interface(study).add_commands([command])
        except CommandApplicationError as e:
            raise exception_class(e.detail) from e

    def normalize_study_by_id(self, study_id: str) -> None:
        """
        Performs several verifications before normalizing a study.
        """
        study = self.get_study(study_id)
        assert_permission(study, StudyPermissionType.READ)  # We're not really modifying the study

        if not is_managed(study):
            raise NotAManagedStudyException(study_id)
        if isinstance(study, VariantStudy):
            raise UnsupportedOperationOnThisStudyType(study_id, "normalize", "raw")
        self.assert_study_unarchived(study)

        self.storage_service.raw_study_service.normalize_study(study)
        self.disk_space_repository.invalidate(study.id)

    def get_raw_content(self, uuid: str, path: str, depth: int, formatted: bool) -> Any:
        """
        Returns the content of a file based on the provided arguments.

        Input values:
        - StorageMode.DATABASE: Only works for matrices.
        - StorageMode.FILESYSTEM: Works for all paths.

        Output values:
        - Works for all paths.

        Depending on the type of path, it may return the following types of data:
          - an arbitrary dictionary (ini files ...)
          - a dataframe (input matrices ...)
          - raw file content (arbitrary user files ...)

        This allows callers to handle the result as most appropriate.
        """
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        self.assert_study_unarchived(study)
        url = [item for item in path.split("/") if item]

        ######## Outputs ########

        if url and url[0] == "output":
            return self._get_outputs_access().get_output_raw_content(study.id, url[1], url[2:], formatted)

        ######## Inputs ########

        # We need to handle matrices differently if our study is stored in DB
        if study.storage_mode == StorageMode.DATABASE:
            return _get_matrix_from_path(self.get_study_interface(study), PurePosixPath(path))

        else:
            file_study = self.get_file_study(study)
            node, relative_url = file_study.tree.get_node_and_remainder(url)

            # Return a dataframe when possible instead of less memory & computation - efficient python objects
            if isinstance(node, InputSeriesMatrix):
                return node.parse_as_dataframe()

            return node.get(url=relative_url, depth=depth, formatted=formatted)

    def get_study_data(self, uuid: str) -> StudyDataDTO:
        study = self.get_study(uuid)
        assert_permission(study, StudyPermissionType.READ)
        study_interface = self.get_study_interface(study)
        dao = study_interface.get_study_dao()

        ##########################
        # Study metadata
        ##########################

        obj: dict[str, Any] = {
            "metadata": {"version": study_interface.version, "name": study.name, "folder": study.folder}
        }

        ##########################
        # Areas
        ##########################

        area_properties = dao.get_all_area_properties()
        area_names = {a.id: a.name for a in dao.get_all_areas_info()}
        thermal_clusters = dao.get_all_thermals()
        st_storages = dao.get_all_st_storages()
        st_storages_constraints = dao.get_all_st_storage_additional_constraints()
        hydro_properties = dao.get_all_hydro_properties()
        study_version = dao.get_version()

        # Fields relative to a specific version
        all_reserve_global_parameters = {}
        all_reserve_definitions = {}
        all_thermal_reserve_symmetries = {}
        all_thermal_reserve_certifications = {}
        all_st_storage_reserve_symmetries = {}
        all_st_storage_reserve_certifications = {}
        all_hydro_reserve_symmetries = {}
        all_hydro_reserve_certifications = {}
        if study_version >= STUDY_VERSION_10_2:
            all_reserve_global_parameters = dao.get_all_reserves_global_parameters()
            all_reserve_definitions = dao.get_all_reserve_definitions()
            all_thermal_reserve_symmetries = dao.get_all_thermal_reserve_symmetries()
            all_thermal_reserve_certifications = dao.get_all_thermal_reserve_certifications()
            all_st_storage_reserve_symmetries = dao.get_all_st_storage_reserve_symmetries()
            all_st_storage_reserve_certifications = dao.get_all_st_storage_reserve_certifications()
            all_hydro_reserve_symmetries = dao.get_all_hydro_reserve_symmetries()
            all_hydro_reserve_certifications = dao.get_all_hydro_reserve_certifications()

        try:
            renewable_clusters = dao.get_all_renewables()
        except ChildNotFoundError:  # Can happen, according to the enr-modeling
            renewable_clusters = {}

        areas = []
        for area_id, properties in area_properties.items():
            area: dict[str, Any] = {
                "id": area_id,
                "name": area_names[area_id],
                "properties": properties,
                "thermals": [],
                "renewables": renewable_clusters.get(area_id, {}).values(),
                "st_storages": [],
                "ui": dao.get_area_ui(area_id),
            }

            # Reserve certifications
            reordered_thermal_certifications: dict[str, dict[str, ThermalReserveCertification]] = {}
            all_thermal_certifications_for_area = all_thermal_reserve_certifications.get(area_id, {})
            for reserve_id, value in all_thermal_certifications_for_area.items():
                for thermal_id, thermal_certification in value.items():
                    reordered_thermal_certifications.setdefault(thermal_id, {})[reserve_id] = thermal_certification

            reordered_st_storage_certifications: dict[str, dict[str, StorageReserveCertification]] = {}
            all_st_storage_certifications_for_area = all_st_storage_reserve_certifications.get(area_id, {})
            for reserve_id, values in all_st_storage_certifications_for_area.items():
                for sts_id, sts_certification in values.items():
                    reordered_st_storage_certifications.setdefault(sts_id, {})[reserve_id] = sts_certification

            # Thermals
            thermals_dict = thermal_clusters.get(area_id, {})
            for thermal_id, thermal in thermals_dict.items():
                data = {**thermal.model_dump()}
                if study_version >= STUDY_VERSION_10_2:
                    lowered_id = thermal_id.lower()
                    data["reserve_symmetries"] = all_thermal_reserve_symmetries.get(area_id, {}).get(lowered_id, [])
                    data["reserve_certifications"] = reordered_thermal_certifications.get(lowered_id, {})
                area["thermals"].append(data)

            # Short-term storages
            storage_dict = st_storages.get(area_id, {})
            for storage_id, storage in storage_dict.items():
                sts_constraints = st_storages_constraints.get(area_id, {}).get(storage_id, [])
                data = {**storage.model_dump(), "constraints": sts_constraints}
                if study_version >= STUDY_VERSION_10_2:
                    data["reserve_symmetries"] = all_st_storage_reserve_symmetries.get(area_id, {}).get(storage_id, [])
                    data["reserve_certifications"] = reordered_st_storage_certifications.get(storage_id, {})
                area["st_storages"].append(data)

            # Hydro
            hydro_allocation = dao.get_hydro_allocation(area_id)
            hydro_dict: dict[str, Any] = {
                "allocation": hydro_allocation,
                "management_options": hydro_properties[area_id].management_options,
                "inflow_structure": hydro_properties[area_id].inflow_structure,
            }
            if study_version >= STUDY_VERSION_10_2:
                hydro_dict["reserve_symmetries"] = all_hydro_reserve_symmetries.get(area_id, [])
                hydro_dict["reserve_certifications"] = all_hydro_reserve_certifications.get(area_id, {})

            area["hydro"] = hydro_dict

            # Reserve global parameters and definitions
            if study_version >= STUDY_VERSION_10_2:
                area["reserve_global_parameters"] = all_reserve_global_parameters.get(area_id, {})
                area["reserve_definitions"] = list(all_reserve_definitions.get(area_id, {}).values())

            areas.append(area)

        obj["areas"] = areas

        ##########################
        # Links , BCs and districts
        ##########################

        obj["links"] = dao.get_links()
        obj["binding_constraints"] = self.binding_constraint_manager.get_binding_constraints(study_interface)
        obj["districts"] = self.district_manager.get_districts(study_interface)

        ##########################
        # Settings
        ##########################

        obj["settings"] = {
            "time_series": dao.get_timeseries_config(),
            "general": dao.get_general_config(),
            "advanced_parameters": dao.get_advanced_parameters(),
            "playlist": dao.get_playlist_config(),
            "thematic_trimming": dao.get_thematic_trimming(),
            "optimization": dao.get_optimization_preferences(),
            "adequacy_patch": dao.get_adequacy_patch_parameters(),
        }

        ##########################
        # Xpansion
        ##########################

        try:
            xpansion_settings = self.get_xpansion_settings(uuid)
            if xpansion_settings.additional_constraints:
                xpansion_constraint = dao.get_xpansion_resource(
                    XpansionResourceFileType.CONSTRAINTS, xpansion_settings.additional_constraints
                )
                assert isinstance(xpansion_constraint, bytes)
                constraint_as_dict = IniReader().read(io.StringIO(xpansion_constraint.decode("utf-8")))
                constraints = []
                for constraint in constraint_as_dict.values():
                    constraint_model_args = {
                        "name": constraint.pop("name"),
                        "sign": constraint.pop("sign"),
                        "right_hand_side": constraint.pop("rhs"),
                        "candidates_coefficients": {},
                    }
                    for candidate, coefficient in constraint.items():
                        constraint_model_args["candidates_coefficients"][candidate] = coefficient
                    constraints.append(constraint_model_args)
            else:
                constraints = []

            xpansion = {
                "settings": xpansion_settings,
                "candidates": dao.get_all_xpansion_candidates(),
                "constraints": constraints,
            }

        except ChildNotFoundError, XpansionConfigurationDoesNotExist:
            xpansion = None

        obj["xpansion"] = xpansion

        ##########################
        # GEMS
        ##########################

        # Filesystem studies do not support reading GEMS components
        if study_version >= STUDY_VERSION_10_2 and study.storage_mode == StorageMode.DATABASE:
            library = dao.get_library()
            # No library means no GEMS data at all
            if library:
                obj["gems"] = {
                    "libraries": [library],
                    "system": dao.get_system(),
                    "taxonomy": dao.get_taxonomy(),
                    "catalogs": dao.get_catalogs(),
                    "optim_config": dao.get_optim_config(),
                }

        ##########################
        # Return the object
        ##########################

        return StudyDataDTO.model_validate(obj)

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
import itertools
import logging
import tempfile
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO

import pandas as pd
import polars as pl
from fastapi import HTTPException
from starlette.responses import FileResponse

from antarest.core.exceptions import (
    InvalidOutputConversionRequest,
    OutputAlreadyArchived,
    OutputAlreadyExists,
    OutputAlreadyUnarchived,
    OutputGemsViewsNotFound,
    OutputNotFound,
    TaskAlreadyRunning,
    UnsupportedOperationOnArchivedOutput,
)
from antarest.core.files_tree import FilesTree, FilesTreeBuilder
from antarest.core.filetransfer.model import FileDownloadTaskDTO
from antarest.core.filetransfer.service import FileTransferManager
from antarest.core.model import StudyPermissionType
from antarest.core.serde.matrix_export import TableExportFormat
from antarest.core.tasks.model import TaskListFilter, TaskResult, TaskStatus, TaskType
from antarest.core.tasks.service import ITaskNotifier, ITaskService
from antarest.core.utils.archives import ArchiveFormat
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.core.utils.files import temp_file_path
from antarest.core.utils.utils import StopWatch, current_time
from antarest.launcher.adapters.abstractlauncher import SimulationLogs
from antarest.launcher.model import LogType
from antarest.login.utils import get_user_id
from antarest.matrixstore.service import ISimpleMatrixService
from antarest.output.filestudy.aggregation import (
    CLUSTER_ID_COL,
)
from antarest.output.filestudy.model import (
    MCYEAR_COL,
    MCAllAreasQueryFile,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
)
from antarest.output.model import (
    OutputVariablesInformation,
    OutputVariablesList,
    OutputViewResponse,
    OutputViewStatus,
)
from antarest.output.model.download import MatrixIndex, StudyDownloadDTO
from antarest.output.model.gems_views import GemsTaxonomyViews, GemsVariablesViewMatrix, GemsViewMatrix, GemsViewQuery
from antarest.output.model.output_id import is_valid_output_id
from antarest.output.repository import OutputRepository
from antarest.output.storage.gems_output_storage import IGemsOutputStorage
from antarest.output.storage.output_storage import (
    IOutputStorage,
    OutputDetails,
    OutputMetadata,
    OutputStorageType,
)
from antarest.output.variable_view.db import create_output_view_db_model, get_output_view_inside_db
from antarest.output.variable_view.matrix_usage_provider import OutputVariablesMatrixUsageProvider
from antarest.output.variable_view.model import (
    OutputItemId,
    check_output_variable_exists,
    get_ids_for_aggregation,
    get_query_file,
)
from antarest.study.business.model.gems.view import GemsTimeGranularity
from antarest.study.model import (
    MatrixFrequency,
    StorageMode,
)
from antarest.study.storage.df_download import export_df_chunks
from antarest.study.storage.rawstudy.model.filesystem.inode import OriginalFile
from antarest.study.storage.rawstudy.model.filesystem.root.output.simulation.mode.mcall.digest import (
    DigestUI,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class StudyMetadata:
    id: str
    name: str
    storage_mode: StorageMode


class IStudyMetadataProvider(ABC):
    """
    Provides a lightweigth, read only, access to studies metadata.
    """

    @abstractmethod
    def get_study_metadata(self, study_id: str) -> StudyMetadata:
        pass

    @abstractmethod
    def assert_permission(self, study_id: str, permission: StudyPermissionType, allow_archived: bool = False) -> None:
        """
        Check if the user has the given permission on the study

        Raises:
            UserHasNotPermissionError: if the user does not have the permission
            UnsupportedOperationOnArchivedStudy: if the study is archived, unless `allow_archived` is set
        """

    @abstractmethod
    def invalidate_disk_space(self, study_id: str) -> None:
        """
        Flags the study so that its disk space is analyzed again.
        Must be called after a change on the outputs of the study.
        """


class OutputVariablesViewMaterializationTask:
    """
    Task to materialize an output variables view
    """

    def __init__(
        self,
        study_id: str,
        output_id: str,
        output_service: "OutputService",
        variable_name: str,
        frequency: MatrixFrequency,
        output_identifier: OutputItemId,
    ) -> None:
        self._study_id = study_id
        self._output_id = output_id
        self._frequency = frequency
        self._variable_name = variable_name
        self._output_service = output_service
        self._output_identifier = output_identifier

    def _materialize_view(self) -> None:
        """Run the task"""
        with temp_file_path(dir=self._output_service._tmp_dir) as tmp_path:
            item_id, subitem_id = get_ids_for_aggregation(self._output_identifier)
            # Calls the aggregation with the right arguments
            task_id = self._output_service.start_aggregate_output_data(
                self._study_id,
                self._output_id,
                get_query_file(self._output_identifier),
                self._frequency,
                TableExportFormat.PARQUET,
                [self._variable_name],
                [item_id],
                tmp_path,
            )

            # Wait for the aggregation to end
            self._output_service._task_service.await_task(task_id)

            # Transform the dataframe to have the expected format
            if subitem_id:
                dataframe = pd.read_parquet(tmp_path, columns=[MCYEAR_COL, self._variable_name, CLUSTER_ID_COL])
                dataframe = dataframe[dataframe[CLUSTER_ID_COL] == subitem_id].drop(columns=[CLUSTER_ID_COL])
            else:
                dataframe = pd.read_parquet(tmp_path, columns=[MCYEAR_COL, self._variable_name])

        # Transform the dataframe to save only what's needed inside DB
        dataframe["idx"] = dataframe.groupby(MCYEAR_COL).cumcount()
        df_pivot = dataframe.pivot(index="idx", columns=MCYEAR_COL, values=self._variable_name)
        matrix_id = self._output_service._matrix_service.create(pl.from_pandas(df_pivot))

        # Save the model inside DB
        db_model = create_output_view_db_model(
            self._study_id,
            self._output_id,
            self._variable_name,
            self._frequency,
            self._output_identifier,
            matrix_id,
        )
        db.session.add(db_model)
        db.session.commit()

    def run_task(self, notifier: ITaskNotifier) -> TaskResult:
        msg = f"Materializing output variables view for study '{self._study_id}' and output '{self._output_id}'"
        notifier.notify_message(msg)
        self._materialize_view()
        msg = f"Successfully materialized output variables view for study '{self._study_id}' and output '{self._output_id}'"
        notifier.notify_message(msg)
        return TaskResult(success=True, message=msg)

    # Make `OutputVariablesViewMaterializationTask` object callable
    __call__ = run_task


def _require_gems_storage(storage: IOutputStorage, output_id: str) -> IGemsOutputStorage:
    if storage.gems is None:
        raise OutputGemsViewsNotFound(output_id)
    return storage.gems


class OutputGemsViewsMaterializationTask:
    """
    Task to materialize the GEMS views of an output
    """

    def __init__(self, study_id: str, output_id: str, output_service: "OutputService") -> None:
        self._study_id = study_id
        self._output_id = output_id
        self._output_service = output_service

    def run_task(self, notifier: ITaskNotifier) -> TaskResult:
        msg = f"Materializing GEMS views for study '{self._study_id}' and output '{self._output_id}'"
        notifier.notify_message(msg)
        storage = self._output_service._find_output_storage(self._study_id, self._output_id)
        _require_gems_storage(storage, self._output_id).materialize_gems_views(self._study_id, self._output_id)
        msg = f"Successfully materialized GEMS views for study '{self._study_id}' and output '{self._output_id}'"
        notifier.notify_message(msg)
        return TaskResult(success=True, message=msg)

    # Make `OutputGemsViewsMaterializationTask` object callable
    __call__ = run_task


class OutputService:
    """
    Service to manage the outputs of studies.

    It relies on a list of `IOutputStorage` implementations, which are responsible for actually storing the outputs.
    Note that the first storage will be considered the default one to used when no storage type is specified.

    Args:
        storages: List of storage which can be used to actually store data.
                  The first storage will be considered the default one to used when no storage type is specified.
        task_service: Task service to use to run tasks. Will be used to run long tasks in the background (export ...)
        file_transfer_manager: Will receive the files produced by export features.
        matrix_service: Service to manage the matrices of outputs. Used in particular for storing variables views.
        tmp_dir: Temporary directory to use for storing intermediate files.
        studies_repository: In charge of providing access to studies metadata, in particular access rights.
    """

    def __init__(
        self,
        storages: Sequence[IOutputStorage],
        task_service: ITaskService,
        file_transfer_manager: FileTransferManager,
        matrix_service: ISimpleMatrixService,
        tmp_dir: Path,
        studies_repository: IStudyMetadataProvider,
        output_repository: OutputRepository,
    ) -> None:
        self._storages = tuple(storages)
        self._task_service = task_service
        self._file_transfer_manager = file_transfer_manager
        self._matrix_service = matrix_service
        self._tmp_dir = tmp_dir
        self._studies_repository = studies_repository
        self._output_repository = output_repository

        OutputVariablesMatrixUsageProvider(self._matrix_service)

    def _find_output_storage(self, study_id: str, output_id: str) -> IOutputStorage:
        if not is_valid_output_id(output_id):
            raise OutputNotFound(output_id)
        for storage in self._storages:
            if storage.output_exists(study_id, output_id):
                return storage
        raise OutputNotFound(output_id)

    def _get_storage_based_on_type(self, storage_type: OutputStorageType | None) -> IOutputStorage:
        """
        Returns the storage for the specified type, or the first one (which is then the default one).
        """
        if not storage_type:
            return self._storages[0]
        for storage in self._storages:
            if storage.storage_type == storage_type:
                return storage
        raise ValueError(f"Output storage {storage_type} does not exist.")

    def get_digest_file(self, study_id: str, output_id: str) -> DigestUI:
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        return self._find_output_storage(study_id, output_id).legacy.get_digest(study_id, output_id)

    def _get_ongoing_variables_view_materialization_task(
        self, item_identifier: OutputItemId, study_id: str, output_id: str, frequency: MatrixFrequency
    ) -> tuple[str | None, str]:
        item_id, subitem_id = get_ids_for_aggregation(item_identifier)
        task_name = f"Materializing output view for study `{study_id}`, output `{output_id}`, frequency `{frequency}`, id `{item_id}`"
        if subitem_id:
            task_name += f" sub_id `{subitem_id}`"

        study_tasks = self._task_service.list_tasks(
            TaskListFilter(
                ref_id=study_id,
                type=[TaskType.OUTPUT_VARIABLES_VIEW_MATERIALIZATION],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
                name=task_name,
            )
        )
        if len(study_tasks) > 0:
            return study_tasks[0].id, task_name
        return None, task_name

    def _get_ongoing_gems_views_materialization_task(self, study_id: str, output_id: str) -> tuple[str | None, str]:
        task_name = f"Materializing GEMS views for study `{study_id}`, output `{output_id}`"
        study_tasks = self._task_service.list_tasks(
            TaskListFilter(
                ref_id=study_id,
                type=[TaskType.OUTPUT_GEMS_VIEWS_MATERIALIZATION],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
                name=task_name,
            )
        )
        if len(study_tasks) > 0:
            return study_tasks[0].id, task_name
        return None, task_name

    @staticmethod
    def _get_output_archive_task_names(study_id: str, study_name: str, output_id: str) -> tuple[str, str]:
        # TODO: why that inconsistency in naming, between the 2 types of tasks ?
        #       Locking would better not be implemented based on the task name, but in a more structured way.
        return (
            f"Archive output {study_id}/{output_id}",
            f"Unarchive output {study_name}/{output_id} ({study_id})",
        )

    def unarchive_output(self, study_id: str, output_id: str) -> str | None:
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        metadata = self._studies_repository.get_study_metadata(study_id)

        storage = self._find_output_storage(study_id, output_id)
        if not storage.is_output_archived(study_id, output_id):
            raise OutputAlreadyUnarchived(output_id)

        archive_task_names = OutputService._get_output_archive_task_names(metadata.id, metadata.name, output_id)
        task_name = archive_task_names[1]

        study_tasks = self._task_service.list_tasks(
            TaskListFilter(
                ref_id=study_id,
                type=[TaskType.UNARCHIVE, TaskType.ARCHIVE],
                status=[TaskStatus.RUNNING, TaskStatus.PENDING],
            )
        )
        if len(list(filter(lambda t: t.name in archive_task_names, study_tasks))):
            raise TaskAlreadyRunning()

        def unarchive_output_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                stopwatch = StopWatch()
                storage.unarchive_study_output(study_id, output_id)
                logger.info(f"Output {output_id} of study {study_id} unarchived in {stopwatch}s")
                self._output_repository.save_unarchiving_date(study_id, output_id, current_time())
                self._studies_repository.invalidate_disk_space(study_id)
                return TaskResult(
                    success=True,
                    message=f"Study output {study_id}/{output_id} successfully unarchived",
                )
            except Exception as e:
                logger.warning(
                    f"Could not unarchive the output {study_id}/{output_id}",
                    exc_info=e,
                )
                raise e

        task_id = self._task_service.add_task(
            unarchive_output_task,
            task_name,
            task_type=TaskType.UNARCHIVE,
            ref_id=study_id,
            progress=None,
            custom_event_messages=None,
        )

        return task_id

    def get_output_details(self, study_id: str) -> list[OutputDetails]:
        """
        Get global result information
        Args:
            study_id: study Id

        Returns: an object containing all needed information
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        logger.info(
            "study %s output listing asked by user %s",
            study_id,
            get_user_id(),
        )
        res = []
        for storage in self._storages:
            res.extend(storage.get_output_details(study_id))
        return res

    def import_outputs(self, outputs_dir: Path, uuid: str) -> None:
        """Used when importing a study which contains outputs"""
        if not outputs_dir.exists():
            return

        storage = self._get_storage(uuid)

        storage.import_outputs(uuid, outputs_dir)

    def _get_storage(self, study_id: str, storage_type: OutputStorageType | None = None) -> IOutputStorage:
        storage = self._get_storage_based_on_type(storage_type)

        if storage.storage_type == OutputStorageType.IN_STUDY_FILE_TREE:
            if self._studies_repository.get_study_metadata(study_id).storage_mode == StorageMode.DATABASE:
                # For DB studies, the study.path does not exist; we want to store the outputs externally
                storage = self._get_storage_based_on_type(OutputStorageType.OUT_OF_STUDY_FILE_TREE)

        return storage

    def import_output(
        self,
        uuid: str,
        output: BinaryIO | Path,
        output_name_suffix: str | None = None,
        auto_unzip: bool = True,
        storage_type: OutputStorageType | None = None,
        logs: SimulationLogs = SimulationLogs.no_logs(),
    ) -> str | None:
        """
        Import specific output simulation inside study

        Args:
            uuid: study uuid
            output: zip file with simulation folder or simulation folder path
            output_name_suffix: optional suffix name for the output
            auto_unzip: add a task to unzip the output after import
            storage_type: in which storage the output should be stored
            logs: simulation logs that should be stored for that output

        Returns:
            output identifier inside the study
        """
        logger.info(f"Importing new output for study {uuid}")
        self._studies_repository.assert_permission(uuid, StudyPermissionType.RUN)

        storage = self._get_storage(uuid, storage_type)

        output_id = storage.import_output(uuid, output, output_name_suffix, logs)

        # for now we just check after the fact that this output_id was actually not conflicting,
        # should be improved in the future so that all storages have access to the already existing IDs.
        for other_storage in [s for s in self._storages if s is not storage]:
            if other_storage.output_exists(uuid, output_id):
                logger.warning(
                    f"Output {output_id} already exists in storage {other_storage.storage_type}, removing it from storage {storage.storage_type}"
                )
                storage.delete_output(uuid, output_id)
                raise OutputAlreadyExists(output_id)

        self._studies_repository.invalidate_disk_space(uuid)
        logger.info(f"output added to study {uuid}")

        # TODO: as commented elsewhere, that workflow should be refactored to not span multiple files
        if output_id and isinstance(output, Path) and output.suffix == ArchiveFormat.ZIP and auto_unzip:
            # Always the case for studies stored on external devices, as they will be unarchived there for performance reasons.
            # It is also possible for managed studies if the option `-z` was used to run the solver.
            self.unarchive_output(uuid, output_id)

        return output_id

    def get_output_time_index(self, study_id: str, output_id: str, frequency: MatrixFrequency) -> MatrixIndex:
        """
        Get the time index (start date and step count) for output matrices with a given frequency.
        Args:
            study_id: ID of the study
            output_id: ID of the output
            frequency: temporal frequency (hourly, daily, weekly, monthly, annually)
        Returns:
            MatrixIndex with start_date, steps, first_week_size and level
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        return self._find_output_storage(study_id, output_id).legacy.get_output_time_index(
            study_id, output_id, frequency
        )

    def export_output(self, study_uuid: str, output_uuid: str) -> FileDownloadTaskDTO:
        """
        Export study output to a zip file.
        Args:
            study_uuid: study id
            output_uuid: output id
        """
        self._studies_repository.assert_permission(study_uuid, StudyPermissionType.READ)
        metadata = self._studies_repository.get_study_metadata(study_uuid)

        logger.info(f"Exporting {output_uuid} from study {study_uuid}")
        export_name = f"Study output {metadata.name}/{output_uuid} export"
        export_file_download = self._file_transfer_manager.request_download(
            f"{study_uuid}_{output_uuid}{ArchiveFormat.ZIP}", export_name
        )
        export_path = Path(export_file_download.path)
        export_id = export_file_download.id

        def export_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                self._find_output_storage(study_uuid, output_uuid).export_output(
                    study_id=study_uuid,
                    output_id=output_uuid,
                    target=export_path,
                )
                self._file_transfer_manager.set_ready(export_id)
                return TaskResult(
                    success=True,
                    message=f"Study output {metadata.name}/{output_uuid} successfully exported",
                )
            except Exception as e:
                self._file_transfer_manager.fail(export_id, str(e))
                raise e

        task_id = self._task_service.add_task(
            export_task,
            export_name,
            task_type=TaskType.EXPORT,
            ref_id=study_uuid,
            progress=None,
            custom_event_messages=None,
        )

        return FileDownloadTaskDTO(file=export_file_download.to_dto(), task=task_id)

    def download_outputs(self, study_id: str, output_id: str, data: StudyDownloadDTO, tmp_file: Path) -> FileResponse:
        """
        Download outputs
        Args:
            study_id: study ID.
            output_id: output ID.
            data: Json parameters.

        Returns: FileResponse containing the asked data.

        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        logger.info(f"Study {study_id} output download asked by {get_user_id()}")

        storage = self._find_output_storage(study_id, output_id)

        result = storage.legacy.get_matrix_aggregation_result(study_id, output_id, data)
        with open(tmp_file, "w", encoding="utf-8") as fh:
            fh.write(result.model_dump_json())

        return FileResponse(tmp_file, headers={"Content-Disposition": "inline"}, media_type="application/json")

    def delete_output(self, uuid: str, output_name: str, allow_archived_study: bool = False) -> None:
        """
        Delete specific output simulation in study
        Args:
            uuid: study uuid
            output_name: output simulation name
            allow_archived_study: whether the output may be deleted although its study is archived,
                which is needed to delete the study itself.

        Returns:

        """
        self._studies_repository.assert_permission(uuid, StudyPermissionType.WRITE, allow_archived=allow_archived_study)

        self._find_output_storage(uuid, output_name).delete_output(uuid, output_name)

        self._output_repository.delete(uuid, output_name)
        self._studies_repository.invalidate_disk_space(uuid)

        logger.info(f"Output {output_name} deleted from study {uuid}")

    def on_study_unarchived(self, study_id: str) -> None:
        """Renew the grace period of outputs restored with the study."""
        now = current_time()
        for storage in self._storages:
            if storage.storage_type == OutputStorageType.IN_STUDY_FILE_TREE:
                for output in storage.list_outputs(study_id):
                    if not output.archived:
                        self._output_repository.save_unarchiving_date(study_id, output.id, now)

    def get_outputs_to_archive(self, study_id: str, cutoff: datetime) -> list[str]:
        """Select file outputs by their last unarchiving date, falling back to their ID date."""
        unarchiving_dates = {o.output_id: o.last_unarchiving_date for o in self._output_repository.get_all(study_id)}
        return [
            output.id
            for storage in self._storages
            if storage.storage_type != OutputStorageType.V2
            for output in storage.list_outputs(study_id)
            if not output.archived and self._is_output_older_than(output.id, unarchiving_dates.get(output.id), cutoff)
        ]

    def has_outputs_newer_than(self, study_id: str, date: datetime) -> bool:
        """Tells whether an output of the study was created or unarchived after the given date."""
        unarchiving_dates = {o.output_id: o.last_unarchiving_date for o in self._output_repository.get_all(study_id)}
        return any(
            not self._is_output_older_than(output.id, unarchiving_dates.get(output.id), date)
            for output in self.list_outputs(study_id)
        )

    @staticmethod
    def _is_output_older_than(output_id: str, last_unarchiving_date: datetime | None, cutoff: datetime) -> bool:
        if last_unarchiving_date is not None:
            return last_unarchiving_date <= cutoff
        try:
            return datetime.strptime(output_id[:13], "%Y%m%d-%H%M") <= cutoff
        except ValueError:
            logger.warning("Skipping automatic archival of output %s: invalid date in output ID", output_id)
            return False

    def archive_output(
        self,
        study_id: str,
        output_id: str,
        force: bool = False,
        archive_before: datetime | None = None,
    ) -> str | None:
        self._studies_repository.assert_permission(study_id, StudyPermissionType.WRITE)
        metadata = self._studies_repository.get_study_metadata(study_id)

        storage = self._find_output_storage(study_id, output_id)
        if storage.is_output_archived(study_id, output_id):
            raise OutputAlreadyArchived(output_id)

        archive_task_names = self._get_output_archive_task_names(metadata.id, metadata.name, output_id)
        task_name = archive_task_names[0]

        if not force:
            study_tasks = self._task_service.list_tasks(
                TaskListFilter(
                    ref_id=study_id,
                    type=[TaskType.UNARCHIVE, TaskType.ARCHIVE],
                    status=[TaskStatus.RUNNING, TaskStatus.PENDING],
                )
            )
            if (archive_before is not None and study_tasks) or any(
                task.name in archive_task_names for task in study_tasks
            ):
                raise TaskAlreadyRunning()

        def archive_output_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                # For automatic archiving, recheck eligibility in case the output was unarchived after selection.
                if archive_before is not None:
                    output = self._output_repository.get(study_id, output_id)
                    last_unarchiving_date = output.last_unarchiving_date if output else None
                    if not self._is_output_older_than(output_id, last_unarchiving_date, archive_before):
                        return TaskResult(
                            success=True,
                            message="Automatic archiving skipped: output no longer eligible",
                            return_value="skipped",
                        )
                stopwatch = StopWatch()
                storage.archive_study_output(study_id, output_id)
                logger.info(f"Output {output_id} of study {study_id} archived in {stopwatch}s")
                self._output_repository.invalidate_disk_usage(study_id, output_id)
                self._studies_repository.invalidate_disk_space(study_id)
                return TaskResult(
                    success=True,
                    message=f"Study output {study_id}/{output_id} successfully archived",
                )
            except Exception as e:
                logger.warning(
                    f"Could not archive the output {study_id}/{output_id}",
                    exc_info=e,
                )
                raise e

        task_id = self._task_service.add_task(
            archive_output_task,
            task_name,
            task_type=TaskType.ARCHIVE,
            ref_id=study_id,
            progress=None,
            custom_event_messages=None,
        )

        return task_id

    def create_aggregated_output_data_download(
        self,
        uuid: str,
        output_id: str,
        query_file: MCIndAreasQueryFile | MCAllAreasQueryFile | MCIndLinksQueryFile | MCAllLinksQueryFile,
        frequency: MatrixFrequency,
        export_format: TableExportFormat,
        columns_names: Sequence[str],
        ids_to_consider: Sequence[str],
        download_name: str,
        download_log: str,
        download_expiration_time_in_minutes: int,
        mc_years: Sequence[int] | None = None,
    ) -> str:
        """
        Creates a download, and starts the task to fill it with aggregated output data.

        Returns:
            the ID of the download, which will be filled with output data.
        """
        self._studies_repository.assert_permission(uuid, StudyPermissionType.READ)
        study_name = self._studies_repository.get_study_metadata(uuid).name
        logger.info(download_log)
        file_download = self._file_transfer_manager.request_download(
            f"{study_name}-{uuid}-{output_id}{export_format.suffix}",
            download_name,
            expiration_time_in_minutes=download_expiration_time_in_minutes,
        )
        file_download_path = Path(file_download.path)
        download_id: str = file_download.id

        self.start_aggregate_output_data(
            uuid,
            output_id,
            query_file,
            frequency,
            export_format,
            columns_names,
            ids_to_consider,
            file_download_path,
            mc_years=mc_years,
            on_success=lambda: self._file_transfer_manager.set_ready(download_id, use_notification=False),
            on_failure=lambda e: self._file_transfer_manager.fail(download_id, str(e)),
        )

        return download_id

    def start_aggregate_output_data(
        self,
        uuid: str,
        output_id: str,
        query_file: MCIndAreasQueryFile | MCAllAreasQueryFile | MCIndLinksQueryFile | MCAllLinksQueryFile,
        frequency: MatrixFrequency,
        export_format: TableExportFormat,
        columns_names: Sequence[str],
        ids_to_consider: Sequence[str],
        file_path: Path,
        mc_years: Sequence[int] | None = None,
        on_success: Callable[[], None] | None = None,
        on_failure: Callable[[Exception], None] | None = None,
    ) -> str:
        """
        Starts a task aggregating output data based on several filtering conditions.

        Args:
            uuid: study uuid
            output_id: simulation output ID
            query_file: which types of data to retrieve: "values", "details", "details-st-storage", "details-res", "ids"
            frequency: yearly, monthly, weekly, daily or hourly.
            export_format: format of the export file
            columns_names: regexes (if details) or columns to be selected, if empty, all columns are selected
            ids_to_consider: list of areas or links ids to consider, if empty, all areas are selected
            file_path: path of the file where output aggregation data will be stored
            mc_years: list of monte-carlo years, if empty, all years are selected (only for mc-ind)
            on_success: callback to be called when the task is completed successfully
            on_failure: callback to be called when the task fails with an exception

        Returns:
            Aggregation task id
        """
        self._studies_repository.assert_permission(uuid, StudyPermissionType.READ)

        def aggregate_output_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                stopwatch = StopWatch()
                logger.info(f"Launch aggregation step for output '{output_id}' of study '{uuid}'.")

                results = self._find_output_storage(uuid, output_id).legacy.aggregate_output_data(
                    uuid,
                    output_id,
                    query_file,
                    frequency,
                    ids_to_consider,
                    columns_names,
                    mc_years,
                )
                export_df_chunks(self._tmp_dir, file_path, results, export_format)

                logger.info(f"Created aggregated outputs file '{file_path}' in {stopwatch}s.")

                if on_success:
                    on_success()

                logger.info(f"Aggregated output file '{file_path}' is ready for download.")
                return TaskResult(
                    success=True,
                    message=f"Successfully aggregated output data for study '{uuid}'."
                    f" Results are stored in '{file_path}'.",
                )

            except Exception as e:
                if on_failure:
                    on_failure(e)
                raise e

        task_id = self._task_service.add_task(
            aggregate_output_task,
            f"Aggregate output {output_id} of study {uuid}.",
            task_type=TaskType.OUTPUT_AGGREGATION,
            ref_id=uuid,
            progress=None,
            custom_event_messages=None,
        )

        return task_id

    def get_output_variables_list(self, study_id: str, output_id: str) -> OutputVariablesList:
        """
        Returns the list of variables concerning a given output.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)

        storage = self._find_output_storage(study_id, output_id)
        return storage.legacy.get_variables_list(study_id, output_id)

    def get_output_variables_information(self, study_id: str, output_id: str) -> OutputVariablesInformation:
        """
        Endpoint used by ImaGrid
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)

        variables_list = self.get_output_variables_list(study_id, output_id)
        return OutputVariablesInformation.from_variables_list(variables_list)

    def get_output_variables_view(
        self,
        study_id: str,
        output_id: str,
        output_item_id: OutputItemId,
        variable_name: str,
        frequency: MatrixFrequency,
        with_index: bool = False,
    ) -> pd.DataFrame | OutputViewResponse:
        """
        If the view is already registered in DB, updates its `last_read` value and returns it.
        Else, returns a pydantic model specifying if the view materialization is in progress or not.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)

        db_model = get_output_view_inside_db(study_id, output_id, variable_name, frequency, output_item_id)
        if db_model is not None:
            # Update `last_read` value inside DB
            db_model.last_read = current_time()
            db.session.merge(db_model)
            db.session.commit()

            # Get the dataframe inside the matrix-store
            polars_df = self._matrix_service.get(db_model.matrix_id)
            # Convert it to pandas and use np.NaN as null values for backward compatibility
            if not all(dtype.is_numeric() for dtype in polars_df.dtypes):
                polars_df = polars_df.with_columns(pl.all().cast(pl.Float64))
            df = polars_df.to_pandas()
            if with_index:
                matrix_index = self.get_output_time_index(study_id, output_id, frequency)
                matrix_index.set_as_df_index(df)
            return df

        # Checks if the asked couple `variable name` / `output_identifier` exists for the output
        available_variables = self.get_output_variables_list(study_id, output_id)
        check_output_variable_exists(output_id, variable_name, available_variables, output_item_id)

        # Return a 404 Response with a body specifying if the materialization is in progress or not.
        task_id, _ = self._get_ongoing_variables_view_materialization_task(
            output_item_id, study_id, output_id, frequency
        )
        status = OutputViewStatus.IN_PROGRESS if task_id else OutputViewStatus.NOT_FOUND
        return OutputViewResponse(status=status, task_id=task_id)

    def materialize_output_variables_view(
        self,
        study_id: str,
        output_id: str,
        output_item_id: OutputItemId,
        variable_name: str,
        frequency: MatrixFrequency,
    ) -> str:
        """
        If the view is already registered in DB, raise an HTTP Conflict error.
        Else, launch a task that fetches the required data and stores it inside the database.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)

        db_model = get_output_view_inside_db(study_id, output_id, variable_name, frequency, output_item_id)
        if db_model is not None:
            raise HTTPException(status_code=417, detail="The output variables view is already materialized in DB")

        # If a task materializing the same view is already running, returns its id
        task_id, task_name = self._get_ongoing_variables_view_materialization_task(
            output_item_id, study_id, output_id, frequency
        )
        if task_id:
            return task_id

        # Checks the asked couple `variable name` / `object_id` exists for the output
        available_variables = self.get_output_variables_list(study_id, output_id)
        check_output_variable_exists(output_id, variable_name, available_variables, output_item_id)

        # Materialize the view
        task = OutputVariablesViewMaterializationTask(
            study_id, output_id, self, variable_name, frequency, output_item_id
        )

        return self._task_service.add_task(
            task,
            task_name,
            task_type=TaskType.OUTPUT_VARIABLES_VIEW_MATERIALIZATION,
            ref_id=study_id,
            progress=0,
            custom_event_messages=None,
        )

    def copy_output(self, src_study_id: str, target_study_id: str, output_name: str) -> None:
        """
        Copies one output from src_study_id to target_study_id.
        """
        self._studies_repository.assert_permission(src_study_id, StudyPermissionType.READ)
        self._studies_repository.assert_permission(target_study_id, StudyPermissionType.WRITE)
        self._find_output_storage(src_study_id, output_name).copy_output(src_study_id, target_study_id, output_name)

    def write_output_to_dir(self, study_id: str, output_id: str, outputs_dir: Path) -> None:
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        self._find_output_storage(study_id, output_id).write_output_to_dir(study_id, output_id, outputs_dir)

    def list_outputs(self, study_id: str) -> Iterable[OutputMetadata]:
        return itertools.chain(*(s.list_outputs(study_id) for s in self._storages))

    def get_logs(self, study_id: str, output_id: str, log_type: LogType) -> str:
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        return self._find_output_storage(study_id, output_id).get_logs(study_id, output_id, log_type)

    def get_disk_usage(self, study_id: str, output_id: str) -> int:
        output = self._output_repository.get(study_id, output_id)
        if output and output.disk_space_bytes is not None:
            return output.disk_space_bytes
        else:
            disk_usage = self._find_output_storage(study_id, output_id).get_disk_usage(study_id, output_id)
            self._output_repository.save_disk_usage(study_id, output_id, disk_usage)
            return disk_usage

    def convert_output(self, study_id: str, output_id: str, storage_type: OutputStorageType) -> None:
        """
        Converts an output to a different storage.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.WRITE)
        current_storage = self._find_output_storage(study_id, output_id)
        target_storage = next((s for s in self._storages if s.storage_type == storage_type), None)
        if target_storage is None:
            raise InvalidOutputConversionRequest(f"Storage type {storage_type} not found")
        if current_storage == target_storage:
            raise InvalidOutputConversionRequest(f"Output is already stored in {storage_type}")

        with tempfile.TemporaryDirectory(dir=self._tmp_dir) as tmp_dir:
            tmp_zip = Path(tmp_dir) / f"{output_id}.zip"
            current_storage.export_output(study_id, output_id, tmp_zip)
            target_storage.import_output(study_id, tmp_zip)
            current_storage.delete_output(study_id, output_id)

        self._output_repository.invalidate_disk_usage(study_id, output_id)
        self._studies_repository.invalidate_disk_space(study_id)

    def get_output_raw_content(self, study_id: str, output_id: str, url: list[str], formatted: bool) -> Any:
        return self._find_output_storage(study_id, output_id).get_raw_content(study_id, output_id, url, formatted)

    def get_matrix_as_dataframe(
        self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
    ) -> pd.DataFrame:
        return self._find_output_storage(study_id, output_id).legacy.get_matrix_as_dataframe(
            study_id, output_id, url, frequency
        )

    def get_original_file(self, study_id: str, output_id: str, url: list[str]) -> OriginalFile:
        return self._find_output_storage(study_id, output_id).get_original_file(study_id, output_id, url)

    def _find_unarchived_output_storage(self, study_id: str, output_id: str) -> IOutputStorage:
        """
        Raises:
            OutputNotFound: if the output does not exist.
            UnsupportedOperationOnArchivedOutput: if the output is archived.
        """
        storage = self._find_output_storage(study_id, output_id)
        if storage.is_output_archived(study_id, output_id):
            raise UnsupportedOperationOnArchivedOutput(output_id)
        return storage

    def get_raw_files_tree(self, study_id: str, output_id: str) -> FilesTree:
        """
        Returns the tree structure of all the files of the output, as written by the simulator.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_unarchived_output_storage(study_id, output_id)
        builder = FilesTreeBuilder()
        for file in storage.list_raw_files(study_id, output_id):
            builder.add_file(file)
        return builder.tree

    def read_raw_file(self, study_id: str, output_id: str, path: PurePosixPath) -> bytes:
        """
        Returns the content of the output file located at `path` (relative to the output root).
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_unarchived_output_storage(study_id, output_id)
        return storage.read_raw_file(study_id, output_id, path)

    def get_gems_views(self, study_id: str, output_id: str) -> list[GemsTaxonomyViews] | OutputViewResponse:
        """
        If the GEMS views of the output are already registered in DB, returns them.
        Else, returns a pydantic model specifying if the views materialization is in progress or not.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_output_storage(study_id, output_id)
        if storage.is_output_archived(study_id, output_id):
            raise UnsupportedOperationOnArchivedOutput(output_id)

        views = _require_gems_storage(storage, output_id).get_gems_views(study_id, output_id)
        if views is not None:
            return views

        # Return a 404 Response with a body specifying if the materialization is in progress or not.
        task_id, _ = self._get_ongoing_gems_views_materialization_task(study_id, output_id)
        status = OutputViewStatus.IN_PROGRESS if task_id else OutputViewStatus.NOT_FOUND
        return OutputViewResponse(status=status, task_id=task_id)

    def materialize_gems_views(self, study_id: str, output_id: str) -> str:
        """
        If the GEMS views of the output are already registered in DB, raise an HTTP Conflict error.
        Else, launch a task that reads them from the output and stores them inside the database.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_output_storage(study_id, output_id)
        if storage.is_output_archived(study_id, output_id):
            raise UnsupportedOperationOnArchivedOutput(output_id)

        if _require_gems_storage(storage, output_id).get_gems_views(study_id, output_id) is not None:
            raise HTTPException(status_code=417, detail="The output GEMS views are already materialized in DB")

        # If a task materializing the same views is already running, returns its id
        task_id, task_name = self._get_ongoing_gems_views_materialization_task(study_id, output_id)
        if task_id:
            return task_id

        task = OutputGemsViewsMaterializationTask(study_id, output_id, self)

        return self._task_service.add_task(
            task,
            task_name,
            task_type=TaskType.OUTPUT_GEMS_VIEWS_MATERIALIZATION,
            ref_id=study_id,
            progress=0,
            custom_event_messages=None,
        )

    def get_gems_view_matrix(
        self,
        study_id: str,
        output_id: str,
        view_id: str,
        time_granularity: GemsTimeGranularity,
        metric_location: str,
        mc_year: int | None,
    ) -> GemsViewMatrix:
        """
        Returns one location of a GEMS view as a matrix: one Monte Carlo year, or the statistics without one.
        The GEMS views must be materialized.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_unarchived_output_storage(study_id, output_id)
        return _require_gems_storage(storage, output_id).get_gems_view_matrix(
            study_id, output_id, view_id, time_granularity, metric_location, mc_year
        )

    def get_gems_variable_view(
        self,
        study_id: str,
        output_id: str,
        view_id: str,
        time_granularity: GemsTimeGranularity,
        metric_location: str,
        metric_id: str,
        breakdown_properties: dict[str, str] | None = None,
    ) -> GemsVariablesViewMatrix:
        """
        Returns a matrix corresponding to values of all scenarios for a pair (metric_location, metric_id) of a GEMS view.
        The GEMS views must be materialized.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        storage = self._find_unarchived_output_storage(study_id, output_id)
        return _require_gems_storage(storage, output_id).get_gems_variables_view(
            study_id, output_id, view_id, time_granularity, metric_location, metric_id, breakdown_properties
        )

    def create_gems_view_download(
        self,
        study_id: str,
        output_id: str,
        query: GemsViewQuery,
        download_expiration_time_in_minutes: int,
    ) -> str:
        """
        Returns:
            the ID of the download.
        """
        self._studies_repository.assert_permission(study_id, StudyPermissionType.READ)
        if query.statistics and query.mc_years:
            raise HTTPException(status_code=422, detail="Monte Carlo years cannot be selected with statistics")
        storage = self._find_unarchived_output_storage(study_id, output_id)
        rows = _require_gems_storage(storage, output_id).scan_gems_view(study_id, output_id, query)

        study_name = self._studies_repository.get_study_metadata(study_id).name
        file_download = self._file_transfer_manager.request_download(
            f"{study_name}-{study_id}-{output_id}-{query.view_id}.parquet",
            f"gems_view_{query.view_id}_{study_id}_{output_id}.parquet",
            expiration_time_in_minutes=download_expiration_time_in_minutes,
        )
        download_id: str = file_download.id
        target = Path(file_download.path)

        def export_gems_view_task(notifier: ITaskNotifier) -> TaskResult:
            try:
                rows.sink_parquet(target)
                self._file_transfer_manager.set_ready(download_id, use_notification=False)
            except Exception as e:
                self._file_transfer_manager.fail(download_id, str(e))
                raise
            return TaskResult(
                success=True,
                message=f"Successfully exported GEMS view '{query.view_id}' of output '{output_id}'.",
            )

        self._task_service.add_task(
            export_gems_view_task,
            f"Export GEMS view {query.view_id} of output {output_id} of study {study_id}.",
            task_type=TaskType.OUTPUT_GEMS_VIEW_EXPORT,
            ref_id=study_id,
            progress=None,
            custom_event_messages=None,
        )
        return download_id

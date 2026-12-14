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
import logging
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO
from uuid import uuid4

from typing_extensions import override

from antarest.core.config import Config
from antarest.core.exceptions import (
    OutputAlreadyArchived,
    OutputAlreadyExists,
    OutputAlreadyUnarchived,
    OutputFileNotFound,
    OutputNotFound,
)
from antarest.core.interfaces.cache import ICache
from antarest.core.remote.remote_executor import IRemoteExecutor
from antarest.core.utils.archives import (
    ArchiveFormat,
    archive_dir,
    extract_archive_from_path,
    extract_archive_from_stream,
    is_zip,
    unzip,
)
from antarest.core.utils.utils import StopWatch, is_path_safe
from antarest.launcher.adapters.abstractlauncher import SimulationLogs
from antarest.launcher.model import LogType
from antarest.matrixstore.in_memory import InMemorySimpleMatrixService
from antarest.output.filestudy.metadata import parse_output_config
from antarest.output.storage.gems.file_storage import FileGemsOutputStorage
from antarest.output.storage.gems.repository import FileOutputGemsViewsRepository
from antarest.output.storage.gems.storage import IGemsOutputStorage
from antarest.output.storage.legacy.file_storage import FileLegacyOutputStorage
from antarest.output.storage.legacy.repository import FileOutputVariablesRepository
from antarest.output.storage.legacy.storage import ILegacyOutputStorage
from antarest.output.storage.output_storage import (
    IOutputStorage,
    OutputDetails,
    OutputMetadata,
    OutputSettings,
    OutputStorageType,
)
from antarest.output.storage.outputs_provider import (
    FileStudyOutputs,
    IFileOutputsProvider,
    get_archived_output_path,
    get_output_path,
    is_output_archived,
    require_unarchived_output_path,
)
from antarest.study.model import (
    DEFAULT_WORKSPACE_NAME,
    STUDY_VERSION_8,
)
from antarest.study.storage.rawstudy.model.filesystem.config.files import (
    get_playlist,
    parse_outputs,
    parse_single_output,
)
from antarest.study.storage.rawstudy.model.filesystem.config.model import FileStudyTreeConfig
from antarest.study.storage.rawstudy.model.filesystem.inode import OriginalFile
from antarest.study.storage.rawstudy.model.filesystem.matrix.matrix_storage_context import MatrixStorageContext
from antarest.study.storage.rawstudy.model.filesystem.root.output.output import Output
from antarest.study.storage.utils import (
    extract_output_name,
    fix_study_root,
    get_disk_usage,
    remove_from_cache,
)
from antarest.worker.archive_worker import ArchiveTaskArgs

logger = logging.getLogger(__name__)


def _output_paths(outputs_root: Path, output_name: str) -> tuple[Path, Path]:
    """
    Returns (output_path, archived_output_path) for convenience.
    """
    return get_output_path(outputs_root, output_name), get_archived_output_path(outputs_root, output_name)


def _find_archived_output(outputs_root: Path, output_name: str) -> Path | None:
    possible_path = get_archived_output_path(outputs_root, output_name)
    return possible_path if possible_path.exists() else None


def _copy_output(src_outputs_root: Path, output_id: str, dest_outputs_root: Path) -> None:
    """
    Copies one output from one "outputs" dir to another, keeping the archived state unchanged.
    """
    src_folder = get_output_path(src_outputs_root, output_id)

    if _output_exists(dest_outputs_root, output_id):
        raise OutputAlreadyExists(output_id)

    if src_folder.exists():
        shutil.copytree(src_folder, get_output_path(dest_outputs_root, output_id))
    elif archive_path := _find_archived_output(src_outputs_root, output_id):
        # The src output could be archived
        dest_outputs_root.mkdir(exist_ok=True)
        shutil.copy(archive_path, dest_outputs_root)
    else:
        raise OutputNotFound(output_id)


def _output_exists(outputs_root: Path, output_id: str) -> bool:
    return (
        get_output_path(outputs_root, output_id).is_dir() or get_archived_output_path(outputs_root, output_id).is_file()
    )


def _import_zip_as_archived(
    study_id: str, output_zip_path: Path, study_outputs_path: Path, output_name_suffix: str | None, logs: SimulationLogs
) -> str:
    """Simply moves the zip to destination study/output/<output_name>.zip, with the right name extracted from output
    files."""
    t = StopWatch()

    output_full_name = extract_output_name(output_zip_path, output_name_suffix)
    final_path = get_archived_output_path(study_outputs_path, output_full_name)
    study_outputs_path.mkdir(exist_ok=True)
    shutil.move(output_zip_path, final_path)

    _add_logs(final_path, logs)

    logger.info(f"Copied output for {study_id} in {t}s")
    return output_full_name


def _copy_file(src: Path, dst_root: Path, dst: PurePosixPath) -> None:
    """
    Copies src to dst inside dst_root, dst_root being either a plain directory, or a zip file.
    """
    if is_zip(dst_root):
        with zipfile.ZipFile(dst_root, mode="a") as zf:
            zf.write(src, str(dst))
    else:
        shutil.copyfile(src, dst_root / dst)


def _add_logs(output_dir: Path, logs: SimulationLogs) -> None:
    if logs.out:
        _copy_file(logs.out, output_dir, PurePosixPath("antares-out.log"))
    if logs.err:
        _copy_file(logs.err, output_dir, PurePosixPath("antares-err.log"))


class AbstractFileOutputStorage(IOutputStorage):
    def __init__(
        self,
        outputs_provider: IFileOutputsProvider,
        cache: ICache,
        config: Config,
        remote_executor: IRemoteExecutor,
        variables_repository: FileOutputVariablesRepository,
        gems_views_repository: FileOutputGemsViewsRepository,
        storage_type: OutputStorageType,
    ) -> None:
        self._outputs_provider = outputs_provider
        self._cache = cache
        self._config = config
        self._remote_executor = remote_executor
        self._gems_views_repository = gems_views_repository
        self._storage_type = storage_type
        self._in_study = storage_type == OutputStorageType.IN_STUDY_FILE_TREE
        self._legacy = FileLegacyOutputStorage(outputs_provider, config, variables_repository)
        self._gems = FileGemsOutputStorage(outputs_provider, gems_views_repository)

    @override
    @property
    def legacy(self) -> ILegacyOutputStorage:
        return self._legacy

    @override
    @property
    def gems(self) -> IGemsOutputStorage:
        return self._gems

    @override
    def import_outputs(self, study_id: str, src_outputs_dir: Path) -> None:
        outputs_path = self._outputs_provider.get_outputs(study_id).outputs_path
        outputs_path.mkdir()
        for output in src_outputs_dir.iterdir():
            # `shutil.move` handles the case where `src` and `dst` are not on the same fs, which is the case in production.
            shutil.move(src=output, dst=get_output_path(outputs_path, output.name))

    @override
    def import_output(
        self,
        study_id: str,
        output: BinaryIO | Path,
        output_name_suffix: str | None = None,
        logs: SimulationLogs = SimulationLogs.no_logs(),
    ) -> str:
        """
        Starts by creating a temporary output directory inside the output dir, then copies the provided output into it.

        Finally rename the temp directory to the actual output name.

        In case of a zip path, seems that it's just copied, not extracted. Why that difference in logic ?
        Probably because for external studies, we only want to unarchive it afterwards, at the service level...
        But it's far too implicit !
        """
        study_outputs = self._outputs_provider.get_outputs(study_id)

        # Optimized path to copy outputs on external devices. Will then be unarchived there.
        if isinstance(output, Path) and is_zip(output):
            output_name = _import_zip_as_archived(
                study_id, output, study_outputs.outputs_path, output_name_suffix, logs
            )
            remove_from_cache(self._cache, study_id)
            return output_name

        # Output is first written to a temporary directory which is then moved to the actual output path
        tmp_output_dir = study_outputs.outputs_path / f"imported_output_{str(uuid4())}"
        try:
            if isinstance(output, Path):
                t = StopWatch()
                shutil.copytree(output, tmp_output_dir)
                logger.info(f"Copied output for {study_id} in {t}s")
            else:
                # in case of stream, it's assumed to be an archive which we extract to the temporary output directory
                t = StopWatch()
                extract_archive_from_stream(output, tmp_output_dir)
                fix_study_root(tmp_output_dir)
                logger.info(f"Extracted output for {study_id} in {t}s")

            # Add log files
            _add_logs(tmp_output_dir, logs)

            # Moving temporary directory to actual directory
            output_name = extract_output_name(tmp_output_dir, output_name_suffix)
            try:
                tmp_output_dir.rename(get_output_path(study_outputs.outputs_path, output_name))
            except OSError as e:
                # Happens for Xpansion sensitivity simulation
                if (tmp_output_dir / "sensitivity").is_dir():
                    # Note: This fix only works for 1 sensitivity run on the same output which will cover 99% of cases
                    output_name = f"{output_name}-sensitivity"
                    tmp_output_dir.rename(get_output_path(study_outputs.outputs_path, output_name))
                else:
                    raise e

            remove_from_cache(self._cache, study_id)

            return output_name
        except Exception as e:
            logger.error("Failed to import output", exc_info=e)
            shutil.rmtree(tmp_output_dir, ignore_errors=True)
            raise

    @override
    def get_output_details(self, study_id: str) -> list[OutputDetails]:
        """
        Get the list of output for a study.
        """
        outputs_path = self._outputs_provider.get_outputs(study_id).outputs_path
        simulations = parse_outputs(outputs_path)

        result = []

        for output_id, output_data in simulations.items():
            folder_path = outputs_path / output_id
            if output_data.archived:
                folder_path = outputs_path / f"{output_id}{ArchiveFormat.ZIP}"

            file_metadata = parse_output_config(folder_path)
            settings = OutputSettings(
                general=file_metadata["general"],
                optimization=file_metadata["optimization"],
                playlist=list(get_playlist(file_metadata) or {}),
            )

            output_details = OutputDetails(
                id=output_id,
                name=output_id,
                mode=output_data.mode,
                synthesis=output_data.synthesis,
                by_year=output_data.by_year,
                nb_years=output_data.nbyears,
                archived=output_data.archived,
                storage_type=self._storage_type,
                output_type=output_data.output_type,
                settings=settings,
            )
            result.append(output_details)

        return result

    @override
    def list_outputs(self, study_id: str) -> list[OutputMetadata]:
        """
        Get the list of output for a study.
        """
        outputs_path = self._outputs_provider.get_outputs(study_id).outputs_path
        simulations = parse_outputs(outputs_path)
        return [
            OutputMetadata(id=output_id, in_study=self._in_study, archived=output.archived)
            for output_id, output in simulations.items()
        ]

    @override
    def copy_output(self, src_study_id: str, target_study_id: str, output_id: str) -> None:
        src_outputs_dir = self._outputs_provider.get_outputs(src_study_id).outputs_path
        target_outputs_dir = self._outputs_provider.get_outputs(target_study_id).outputs_path
        _copy_output(src_outputs_dir, output_id, target_outputs_dir)
        remove_from_cache(self._cache, target_study_id)

    @override
    def delete_output(self, study_id: str, output_id: str) -> None:
        """
        Delete a simulation output
        """
        study_outputs = self._outputs_provider.get_outputs(study_id)

        if not _output_exists(study_outputs.outputs_path, output_id):
            raise OutputNotFound(output_id)

        self._gems_views_repository.delete_output_gems_views(study_id, output_id)

        output_path, archived_output_path = _output_paths(study_outputs.outputs_path, output_id)
        if output_path.exists() and output_path.is_dir():
            shutil.rmtree(output_path, ignore_errors=True)
        if archived_output_path.exists():
            archived_output_path.unlink()

        remove_from_cache(self._cache, study_id)

    @override
    def write_output_to_dir(self, study_id: str, output_id: str, parent: Path) -> None:
        """
        Writes outputs in filestudy format into parent directory
        """
        study_outputs = self._outputs_provider.get_outputs(study_id)

        if not _output_exists(study_outputs.outputs_path, output_id):
            raise OutputNotFound(output_id)

        output_path, archived_output_path = _output_paths(study_outputs.outputs_path, output_id)
        if output_path.is_dir():
            shutil.copytree(output_path, parent / output_id, dirs_exist_ok=False)
        elif archived_output_path.is_file():
            extract_archive_from_path(archived_output_path, parent / output_id)

    @override
    def export_output(self, study_id: str, output_id: str, target: Path) -> None:
        """
        Export and compresses study inside zip
        Args:
            study_id: study id
            output_id: output id
            target: path of the file to export to

        Returns: zip file with study files compressed inside
        """
        study_outputs = self._outputs_provider.get_outputs(study_id)

        logger.info(f"Exporting output {output_id} from study {study_id}")

        if not _output_exists(study_outputs.outputs_path, output_id):
            raise OutputNotFound(output_id)

        output_path, archived_output_path = _output_paths(study_outputs.outputs_path, output_id)

        if archived_output_path.exists():
            shutil.copyfile(archived_output_path, target)
            return

        stopwatch = StopWatch()
        archive_dir(output_path, target, archive_format=ArchiveFormat.ZIP)
        logger.info(f"Output {output_id} from study {study_id} exported in {stopwatch}s")

    @override
    def output_exists(self, study_id: str, output_id: str) -> bool:
        """Check if a study output exists."""
        study_outputs = self._outputs_provider.get_outputs(study_id)
        return _output_exists(study_outputs.outputs_path, output_id)

    @override
    def is_output_archived(self, study_id: str, output_id: str) -> bool:
        """Check if a study output is archived."""
        study_outputs = self._outputs_provider.get_outputs(study_id)
        return is_output_archived(study_outputs.outputs_path, output_id)

    @override
    def archive_study_output(self, study_id: str, output_id: str) -> None:
        """Compress to a temporary ZIP before replacing the source with the archive."""
        study_outputs = self._outputs_provider.get_outputs(study_id)
        if is_output_archived(study_outputs.outputs_path, output_id):
            raise OutputAlreadyArchived(output_id)

        output_path, archived_output_path = _output_paths(study_outputs.outputs_path, output_id)
        with tempfile.TemporaryDirectory(dir=output_path.parent, prefix="~archive-", suffix=".tmp") as tmp_dir:
            tmp_archive = Path(tmp_dir) / "output.zip"
            archive_dir(output_path, tmp_archive, archive_format=ArchiveFormat.ZIP)

            tmp_archive.replace(archived_output_path)
            output_path.rename(Path(tmp_dir) / "source")
            remove_from_cache(self._cache, study_id)

    def _remote_unarchive(self, output_id: str, study_outputs: FileStudyOutputs) -> None:
        dest, src = _output_paths(study_outputs.outputs_path, output_id)
        result = self._remote_executor.execute_remote_task(
            f"unarchive_{study_outputs.study_workspace}",
            ArchiveTaskArgs(src=str(src), dest=str(dest)).model_dump(mode="json"),
        )
        if not result.success:
            raise RuntimeError(result.message)

    # noinspection SpellCheckingInspection
    @override
    def unarchive_study_output(self, study_id: str, output_id: str) -> None:
        """Un-archive a study output."""
        study_outputs = self._outputs_provider.get_outputs(study_id)

        if not is_output_archived(study_outputs.outputs_path, output_id):
            raise OutputAlreadyUnarchived(output_id)

        # Specific logic for "external" workspaces: we ask for unarchiving to the remote executor ...
        workspace = study_outputs.study_workspace
        if workspace != DEFAULT_WORKSPACE_NAME:
            self._remote_unarchive(output_id, study_outputs)
            remove_from_cache(self._cache, study_id)
        else:
            study_outputs = self._outputs_provider.get_outputs(study_id)
            output_path, archived_output_path = _output_paths(study_outputs.outputs_path, output_id)
            try:
                unzip(output_path, archived_output_path)
                remove_from_cache(self._cache, study_id)
            except Exception as e:
                logger.warning(
                    f"Failed to unarchive study {study_id} output {output_id}",
                    exc_info=e,
                )
                raise

    @override
    def get_logs(self, study_id: str, output_id: str, log_type: LogType) -> str:
        output_path = self._outputs_provider.get_outputs(study_id).outputs_path

        log_locations = {
            LogType.STDOUT: [Path(output_id) / "antares-out.log", Path(output_id) / "simulation.log"],
            LogType.STDERR: [Path(output_id) / "antares-err.log"],
        }
        for log_location in log_locations[log_type]:
            try:
                # Assume UTF-8 but ignore errors, it's difficult to be sure of log encoding
                # especially because of windows error messages
                file_path = output_path / log_location
                return file_path.read_text(encoding="utf-8", errors="replace")
            except FileNotFoundError:
                pass
        # If all files are missing, we return an empty string for backward compatibility
        return ""

    @override
    def get_disk_usage(self, study_id: str, output_id: str) -> int:
        study_outputs = self._outputs_provider.get_outputs(study_id)
        output_paths = _output_paths(study_outputs.outputs_path, output_id)
        return sum(get_disk_usage(path) for path in output_paths)

    @override
    def get_raw_content(self, study_id: str, output_id: str, url: list[str], formatted: bool) -> Any:
        output_node = self._build_output_node(study_id, output_id)
        return output_node.get([output_id] + url, formatted=formatted)

    @override
    def get_original_file(self, study_id: str, output_id: str, url: list[str]) -> OriginalFile:
        output_node = self._build_output_node(study_id, output_id)
        file_node = output_node.get_node([output_id] + url)
        return file_node.get_file_content()

    @override
    def list_raw_files(self, study_id: str, output_id: str) -> list[PurePosixPath]:
        output_path = require_unarchived_output_path(self._outputs_provider, study_id, output_id)
        return sorted(
            PurePosixPath(p.relative_to(output_path).as_posix()) for p in output_path.rglob("*") if p.is_file()
        )

    @override
    def read_raw_file(self, study_id: str, output_id: str, path: PurePosixPath) -> bytes:
        output_path = require_unarchived_output_path(self._outputs_provider, study_id, output_id)
        file_path = output_path / path
        if not is_path_safe(output_path, path.as_posix()) or not file_path.is_file():
            raise OutputFileNotFound(output_id, path.as_posix())
        return file_path.read_bytes()

    def _build_output_node(self, study_id: str, output_id: str) -> Output:
        study_outputs = self._outputs_provider.get_outputs(study_id)
        outputs_path = study_outputs.outputs_path

        # Build a fake config object to build the `Output` object.
        # This is needed as the parsing logic for each file type is different.
        config = FileStudyTreeConfig(
            study_path=outputs_path,
            path=outputs_path,
            study_id=study_id,
            version=STUDY_VERSION_8,
            output_path=outputs_path,
        )

        # Parse a single output as the parsing can be quite long
        config.outputs = {output_id: parse_single_output(outputs_path, output_id)}

        # The `MatrixStorageContext` is only used for input matrices.
        # But we need one to build the `OutputSimulation` object. So, we build a fake one.
        matrix_storage_context = MatrixStorageContext(matrix_service=InMemorySimpleMatrixService(), is_managed=True)
        return Output(matrix_storage_context, config)

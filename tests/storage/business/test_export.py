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
import shutil
from collections.abc import Callable
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZipFile

import polars as pl
import pytest
from antares.study.version import StudyVersion
from sqlalchemy import delete
from sqlalchemy.orm import Session
from typing_extensions import override

from antarest.blobstore.service import BlobService
from antarest.core.config import InternalMatrixFormat
from antarest.core.interfaces.cache import ICache
from antarest.core.utils.archives import ArchiveFormat, archive_dir
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.matrixstore.repository import MatrixContentRepository, MatrixRepository
from antarest.matrixstore.service import MatrixService
from antarest.output.storage.file.in_study import InStudyFileOutputStorage
from antarest.output.storage.file.outputs_provider import FileStudyOutputs, IFileOutputsProvider
from antarest.study.business.model.thermal_cluster_model import ThermalClusterCreation
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.dao.database.models.area import RESERVES_TABLE
from antarest.study.model import DEFAULT_WORKSPACE_NAME, STUDY_VERSION_8_8, STUDY_VERSION_10_2, StorageMode, Study
from antarest.study.storage.rawstudy.model.filesystem.factory import FileStudy, StudyFactory
from antarest.study.storage.rawstudy.raw_study_service import RawStudyService
from antarest.study.storage.variantstudy.business.matrix_constants_generator import GeneratorMatrixConstants
from antarest.study.storage.variantstudy.model.command.create_area import CreateArea
from antarest.study.storage.variantstudy.model.command.create_cluster import CreateCluster
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from tests.conftest import empty_study_fixture
from tests.db_statement_recorder import DBStatementRecorder
from tests.helpers import build_dao_from_file_study, create_raw_study, dirhash, with_db_context
from tests.test_helpers.outputs import create_minimal_output_dir_from_name


@pytest.mark.parametrize("missing_legacy", [False, True])
@with_db_context
def test_export_10_2_preserves_both_reserve_formats(
    dao_builder: Callable[[StudyVersion], StudyDao],
    db_session: Session,
    command_context: CommandContext,
    raw_study_service: RawStudyService,
    tmp_path: Path,
    missing_legacy: bool,
) -> None:
    dao = dao_builder(STUDY_VERSION_10_2)
    for area_id in ("de", "fr"):
        result = CreateArea(command_context=command_context, area_name=area_id, study_version=STUDY_VERSION_10_2).apply(
            dao
        )
        assert result.status
        assert dao.get_reserves(area_id).shape == (8760, 4)

    # Existing, nonzero legacy reserves must survive normalization and export.
    legacy = pl.DataFrame({str(i): [i + 1.0] * 8760 for i in range(4)})
    dao.save_reserves({"fr": command_context.matrix_service.create(legacy)})
    study = db_session.get(Study, dao.get_study_id())
    assert study is not None
    if missing_legacy:
        # Reproduce studies created before the v10.2 legacy files were restored.
        if study.storage_mode == StorageMode.FILESYSTEM:
            assert study.path is not None
            (Path(study.path) / "input/reserves/de.txt.link").unlink()
        else:
            db_session.execute(delete(RESERVES_TABLE).where(RESERVES_TABLE.c.area_id == "de"))
            db_session.commit()

    destination = tmp_path / "export"
    raw_study_service.export_study_flat(study, destination)
    reserves = destination / "input/reserves"
    assert (reserves / "de.txt").read_text() == ""
    exported_legacy = pl.read_csv(reserves / "fr.txt", separator="\t", has_header=False)
    assert exported_legacy.rows() == legacy.rows()
    for area_id in ("de", "fr"):
        assert (reserves / area_id / "reserves.yml").exists()
        assert not (reserves / f"{area_id}.txt.link").exists()
    if study.path:
        assert not (Path(study.path) / "input/reserves/fr.txt").exists()


def test_export_flat_export_all_files_except_output(
    empty_study_930: FileStudy, raw_study_service: RawStudyService
) -> None:
    study_path = empty_study_930.config.study_path
    tmp_path = study_path.parent

    output_path = study_path / "output"
    output_path.mkdir()
    create_minimal_output_dir_from_name(output_path, "20260219-1111eco")

    # compute hash without outputs
    shutil.copytree(study_path, tmp_path / "copy_without_outputs", ignore=shutil.ignore_patterns("output"))
    hash_without_outputs = dirhash(tmp_path / "copy_without_outputs", "md5")

    # Export should be the same as the one we had without the output dir
    study = create_raw_study(id=empty_study_930.config.study_id, workspace=DEFAULT_WORKSPACE_NAME, path=str(study_path))
    raw_study_service.export_study_flat(study, tmp_path / "export")
    assert not (tmp_path / "export" / "output").exists()
    export_hash = dirhash(tmp_path / "export", "md5")
    assert hash_without_outputs == export_hash


@with_db_context
def test_normalize_denormalized_methods(tmp_path: Path, core_cache: ICache) -> None:
    # Create a real matrix_service with a db connection to test DB queries
    db_session = db.session
    buket_dir = tmp_path / "matrixstore_bucket"
    repo = MatrixRepository(db_session)
    content_repo = MatrixContentRepository(buket_dir, InternalMatrixFormat.FEATHER)
    matrix_service = MatrixService(repo, Mock(), content_repo, Mock(), Mock(), Mock(), Mock())

    # Create a `FileStudy` with this matrix_service
    file_study = empty_study_fixture(STUDY_VERSION_8_8, matrix_service, tmp_path)

    # Create a `RawStudy` object based on the `FileStudy`
    study_path = file_study.config.study_path
    study = create_raw_study(id=file_study.config.study_id, path=str(study_path), workspace=DEFAULT_WORKSPACE_NAME)

    # Use this matrix_service in the raw_study_service and in the command_context
    matrix_constants = GeneratorMatrixConstants(matrix_service)
    matrix_constants.init_constant_matrices()
    blob_service = Mock(spec=BlobService)
    command_context = CommandContext(
        generator_matrix_constants=matrix_constants, matrix_service=matrix_service, blob_service=blob_service
    )
    study_factory = StudyFactory(matrix_service=matrix_service, cache=core_cache)
    raw_study_service = RawStudyService(Mock(), study_factory, Mock(), command_context, Mock())
    dao = build_dao_from_file_study(file_study, command_context, True)

    # Create an area and a thermal with specific matrices to have real DB matrices in our study
    version = file_study.config.version
    cmd: ICommand = CreateArea(command_context=command_context, area_name="fr", study_version=version)
    output = cmd.apply(dao)
    assert output.status
    cmd = CreateCluster(
        area_id="fr",
        parameters=ThermalClusterCreation(name="th1"),
        prepro=8760 * [[2]],
        command_context=command_context,
        study_version=version,
    )
    output = cmd.apply(dao)
    assert output.status

    # Ensures the matrix is normalized for now
    normalized_path = study_path / "input" / "load" / "series" / "load_fr.txt.link"
    denormalized_path = study_path / "input" / "load" / "series" / "load_fr.txt"
    assert normalized_path.exists()
    content = normalized_path.read_text()
    assert not denormalized_path.exists()

    # Normalize the study
    with DBStatementRecorder(db_session.get_bind().engine) as db_recorder:
        raw_study_service.normalize_study(study)
        assert len(db_recorder.sql_statements) == 0  # no DB request as there is nothing to do

    assert normalized_path.read_text() == content
    assert not denormalized_path.exists()

    # Denormalize the study
    with DBStatementRecorder(db_session.get_bind().engine) as db_recorder:
        raw_study_service._file_study_storage.denormalize_study(study)
        assert len(db_recorder.sql_statements) == 1  # 1 DB request for all matrices

    assert not normalized_path.exists()
    assert denormalized_path.exists()
    dataframe = denormalized_path.read_bytes()

    # Denormalize again
    with DBStatementRecorder(db_session.get_bind().engine) as db_recorder:
        raw_study_service._file_study_storage.denormalize_study(study)
        assert len(db_recorder.sql_statements) == 0  # no DB request as there is nothing to do

    assert not normalized_path.exists()
    assert denormalized_path.exists()
    assert denormalized_path.read_bytes() == dataframe

    # Normalize the study to come back to the initial point
    with DBStatementRecorder(db_session.get_bind().engine) as db_recorder:
        raw_study_service.normalize_study(study)
        assert len(db_recorder.sql_statements) == 1  # 1 DB request for all matrices

    assert normalized_path.exists()
    assert not denormalized_path.exists()


def test_export_output(tmp_path: Path) -> None:
    output_id = "output_id"
    root = tmp_path / "folder"
    root.mkdir()
    (root / "test").mkdir()
    (root / "test/file.txt").write_text("Bonjour")
    (root / "file.txt").write_text("Hello, World")
    (root / "output" / output_id).mkdir(parents=True)
    (root / "output" / output_id / "file_output.txt").write_text("42")

    export_path = tmp_path / "study.zip"

    study_factory = Mock()

    study = create_raw_study(id="Yo", path=str(root))
    study_tree = Mock()
    study_factory.create_from_fs.return_value = study_tree

    class OutputsProvider(IFileOutputsProvider):
        @override
        def get_outputs(self, study_id: str) -> FileStudyOutputs:
            return FileStudyOutputs(outputs_path=root / "output", study_workspace=DEFAULT_WORKSPACE_NAME)

    output_storage = InStudyFileOutputStorage(
        OutputsProvider(),
        cache=Mock(),
        config=Mock(),
        remote_executor=Mock(),
        variables_repository=Mock(),
        gems_views_repository=Mock(),
    )

    output_storage.export_output(study.id, output_id, export_path)
    zipf = ZipFile(export_path)

    assert "file_output.txt" in zipf.namelist()

    # asserts exporting a zipped output doesn't raise an error
    output_path = root / "output" / output_id
    target_path = root / "output" / f"{output_id}.zip"
    archive_dir(output_path, target_path, True, ArchiveFormat.ZIP)
    output_storage.export_output(study.id, output_id, export_path)

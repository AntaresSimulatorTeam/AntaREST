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

import datetime
import io
import json
import re
import typing as t
import uuid
import zipfile
from pathlib import Path
from unittest.mock import Mock

import numpy as np
import pandas as pd
import polars as pl
import pytest
from fastapi import UploadFile
from sqlalchemy import select
from starlette.datastructures import Headers

from antarest.core.config import Config, InternalMatrixFormat, StorageConfig
from antarest.core.jwt import JWTGroup, JWTUser
from antarest.core.requests import UserHasNotPermissionError
from antarest.core.roles import RoleType
from antarest.core.serde.matrix_export import write_dataframe_in_tsv_format
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.core.utils.polars import create_polars_dataframe
from antarest.core.utils.utils import current_time
from antarest.login.model import Group, GroupDTO, Identity, UserInfo
from antarest.login.utils import current_user_context
from antarest.matrixstore.exceptions import MatrixDataSetNotFound, MatrixNotFound, MatrixNotSupported
from antarest.matrixstore.model import (
    NEW_MATRIX_VERSION,
    Matrix,
    MatrixDataSet,
    MatrixDataSetDTO,
    MatrixDataSetRelation,
    MatrixDataSetUpdateDTO,
    MatrixInfoDTO,
    MatrixMetadataDTO,
    MatrixMismatchDTO,
)
from antarest.matrixstore.parsing import load_matrix
from antarest.matrixstore.repository import compute_hash
from antarest.matrixstore.service import ISimpleMatrixService, MatrixService, check_dataframe_compliance
from tests.conftest import PROJECT_DIR
from tests.helpers import with_db_context

MatrixType = list[list[float]]
TEST_MATRIX: list[list[float]] = [[1, 2, 3], [4, 5, 6]]
resource_path = (
    PROJECT_DIR
    / "tests"
    / "integration"
    / "raw_studies_blueprint"
    / "assets"
    / "aggregate_areas_raw_data"
    / "test-01-all.result.tsv"
)
AGGREGATION_DF = pl.read_csv(resource_path, separator="\t")


@pytest.fixture(name="matrix_service")
def matrix_service_fixture(matrix_service_on_disk: ISimpleMatrixService) -> ISimpleMatrixService:
    return matrix_service_on_disk


class TestMatrixService:
    @with_db_context
    def test_create__nominal_case(self, matrix_service: MatrixService) -> None:
        """Creates a new matrix object with the specified data."""
        # when a matrix is created (inserted) in the service
        data = TEST_MATRIX
        df_to_save = create_polars_dataframe(data)
        matrix_id = matrix_service.create(df_to_save)

        # A "real" hash value is calculated
        assert matrix_id, "ID can't be empty"

        # The matrix is saved in the content repository as a TSV file
        bucket_dir = matrix_service.matrix_content_repository.bucket_dir
        content_path = bucket_dir.joinpath(f"{matrix_id}.tsv")
        saved_df = load_matrix(InternalMatrixFormat.TSV, content_path, matrix_version=NEW_MATRIX_VERSION)
        assert saved_df.equals(df_to_save)

        # A matrix object is stored in the database
        with db():
            obj = matrix_service.repo.get(matrix_id)
            assert obj is not None, f"Missing Matrix object {matrix_id}"
            assert obj.width == len(data[0])
            assert obj.height == len(data)
            now = current_time()
            assert now - datetime.timedelta(seconds=1) <= obj.created_at <= now

    def test_create__side_effect(self, matrix_service: MatrixService) -> None:
        """Creates a new matrix object with the specified data, but fail during saving."""
        # if the matrix can't be created in the service
        matrix_repo = matrix_service.repo
        object.__setattr__(matrix_repo, "save", Mock(side_effect=Exception("database error")))
        with pytest.raises(Exception, match="database error"):
            matrix_service.create(create_polars_dataframe(TEST_MATRIX))

        # the associated matrix file must not be deleted
        bucket_dir = matrix_service.matrix_content_repository.bucket_dir
        tsv_files = list(bucket_dir.glob("*.tsv"))
        assert tsv_files

        # Nothing is stored in the database
        with db():
            assert not db.session.query(Matrix).count()

    @with_db_context
    def test_get(self, matrix_service: MatrixService) -> None:
        """Get a matrix object from the database and the matrix content repository."""
        # when a matrix is created (inserted) in the service
        data = TEST_MATRIX
        matrix_id = matrix_service.create(create_polars_dataframe(data))

        # nominal_case: we can retrieve the matrix and its content
        with db():
            df = matrix_service.get(matrix_id)

        assert df is not None, f"Missing Matrix object {matrix_id}"
        assert df.to_numpy().tolist() == data
        assert list(df.columns) == ["0", "1", "2"]

        # missing_case: the matrix is missing in the database
        with db():
            missing_hash = "8b1a9953c4611296a827abf8c47804d7e6c49c6b"
            with pytest.raises(MatrixNotFound, match=f"Matrix {missing_hash} doesn't exist"):
                matrix_service.get(missing_hash)

    def test_get_matrices(self, matrix_service: MatrixService) -> None:
        parent = resource_path.parent
        matrices = [
            parent / "test-01-all.result.tsv",
            parent / "test-02-all.result.tsv",
            parent / "test-03-all.result.tsv",
            parent / "test-04-all.result.tsv",
            parent / "test-05-all.result.tsv",
            parent / "test-07-all.result.tsv",
            parent / "test-08-all.result.tsv",
        ]
        now = current_time()
        expected_matrices = [
            MatrixMetadataDTO(
                id="ff7589e7632c1f8304949a27fa3ac86107d8ecf198980e67ae7ca062f9036789",
                width=1,
                height=14,
                created_at=now,
                version=2,
            ),
            MatrixMetadataDTO(
                id="539119504d34d284af5a0d0f7d3d28976969aabcdf97cbcbf38f50246d96b6f0",
                width=1,
                height=9,
                created_at=now,
                version=2,
            ),
            MatrixMetadataDTO(
                id="87e70e8b6af459b33be2dbd65d5c814a9225ae77112c9ea791d3abe92379334c",
                width=1,
                height=14,
                created_at=now,
                version=2,
            ),
            MatrixMetadataDTO(
                id="e042c928e846ed944751d1d82edec4be25ee606816e7aefc4b64c9cb6808f2a5",
                width=1,
                height=2,
                created_at=now,
                version=2,
            ),
            MatrixMetadataDTO(
                id="2d62ca219846080b38e2ddf8d0f8f46a9fdeb7854234bfc751519b7502708b93",
                width=1,
                height=14,
                created_at=now,
                version=2,
            ),
            MatrixMetadataDTO(
                id="63c37aca761a6eecc11fc8c6db06f720e72a7c9f7064d8ea3f553ab643468685",
                width=1,
                height=18,
                created_at=now,
                version=2,
            ),
        ]

        with db():
            for matrix in matrices:
                mat = pl.read_csv(matrix)
                matrix_service.create(mat)

            actual_matrices = matrix_service.get_matrices()

            assert len(actual_matrices) == len(expected_matrices)

            for i in range(len(actual_matrices)):
                assert actual_matrices[i].version == expected_matrices[i].version
                assert actual_matrices[i].id == expected_matrices[i].id
                assert actual_matrices[i].height == expected_matrices[i].height
                assert actual_matrices[i].width == expected_matrices[i].width

    @with_db_context
    def test_exists(self, matrix_service: MatrixService) -> None:
        """Test the exists method."""
        # when a matrix is created (inserted) in the service
        data = TEST_MATRIX
        matrix_id = matrix_service.create(create_polars_dataframe(data))

        # nominal_case: we can retrieve the matrix and its content
        with db():
            assert matrix_service.exists(matrix_id)
            missing_hash = "8b1a9953c4611296a827abf8c47804d7e6c49c6b"
            assert not matrix_service.exists(missing_hash)

    @with_db_context
    def test_same_hash_with_int_and_float_matrices(self, matrix_service: MatrixService) -> None:
        data = TEST_MATRIX
        matrix_id = matrix_service.create(create_polars_dataframe(data))
        data_as_float = [[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
        matrix_id_as_float = matrix_service.create(create_polars_dataframe(data_as_float))
        assert matrix_id == matrix_id_as_float

    @with_db_context
    def test_different_hash_with_same_matrices_with_different_headers(self, matrix_service: MatrixService) -> None:
        df1 = pl.DataFrame(np.array(TEST_MATRIX))
        matrix_id = matrix_service.create(df1)
        df1.columns = ["c1", "c2", "c3"]
        other_matrix_id = matrix_service.create(df1)
        assert matrix_id != other_matrix_id

    @with_db_context
    def test_ability_to_save_matrices_with_strings(self, matrix_service: MatrixService) -> None:
        data = [["area_1", "area_2", "area_3"], [1.0, 2.0, 3.0], [4.0, 5.0, 6.0]]
        df = pd.DataFrame(data=data, columns=["c1", "c2", "c3"], dtype=pd.StringDtype())
        matrix_service.create(pl.from_pandas(df))

    @with_db_context
    @pytest.mark.parametrize("matrix_format", ["tsv", "parquet", "feather"])
    def test_get_with_versions(self, matrix_service: MatrixService, matrix_format: str) -> None:
        matrix_service.matrix_content_repository.format = InternalMatrixFormat(matrix_format)
        matrix_id = matrix_service.create(AGGREGATION_DF)
        content = matrix_service.get(matrix_id)
        assert content.equals(AGGREGATION_DF)

    @with_db_context
    def test_delete__nominal_case(self, matrix_service: MatrixService) -> None:
        """Delete a matrix object from the matrix content repository and the database."""
        # when a matrix is created (inserted) in the service
        data = TEST_MATRIX
        matrix_id = matrix_service.create(pl.DataFrame(data))

        # When the matrix id deleted
        with db():
            matrix_service.delete(matrix_id)

        # The matrix in no more available in the content repository
        bucket_dir = matrix_service.matrix_content_repository.bucket_dir
        tsv_files = list(bucket_dir.glob("*.tsv"))
        assert not tsv_files

        # The matrix object is deleted from the database
        with db():
            assert not db.session.query(Matrix).count()

    def test_delete__missing(self, matrix_service: MatrixService) -> None:
        """Delete a matrix object from the matrix content repository and the database."""
        # When the matrix id deleted
        with db():
            missing_hash = "8b1a9953c4611296a827abf8c47804d7e6c49c6b"
            matrix_service.delete(missing_hash)

        # then, the matrix in no more available in the content repository
        bucket_dir = matrix_service.matrix_content_repository.bucket_dir
        tsv_files = list(bucket_dir.glob("*.tsv"))
        assert not tsv_files

        # The matrix object is deleted from the database
        with db():
            assert not db.session.query(Matrix).count()

    @with_db_context
    @pytest.mark.parametrize(
        "data",
        [
            pytest.param(TEST_MATRIX, id="classic-array"),
            pytest.param([[]], id="2D-empty-array"),
        ],
    )
    @pytest.mark.parametrize("content_type", ["application/json", "text/plain"])
    def test_create_by_importation__nominal_case(
        self,
        matrix_service: MatrixService,
        data: MatrixType,
        content_type: str,
    ) -> None:
        """
        Create a new matrix by importing a file.
        The file is either a JSON file or a TSV file.
        """
        # Prepare the matrix data to import
        matrix = np.array(data, dtype=np.float64)
        if content_type == "application/json":
            # JSON format of the array using the dataframe format
            index = list(range(matrix.shape[0]))
            columns = list(range(matrix.shape[1]))
            content = json.dumps({"index": index, "columns": columns, "data": matrix.tolist()})
            buffer = io.BytesIO(content.encode("utf-8"))
            filename = "matrix.json"
            json_format = True
        else:
            # TSV format of the array (without header)
            buffer = io.BytesIO()
            np.savetxt(buffer, matrix, delimiter="\t")
            buffer.seek(0)
            filename = "matrix.txt"
            json_format = False

        # Prepare a UploadFile object using the buffer
        upload_file = _create_upload_file(filename=filename, file=buffer, content_type=content_type)

        # when a matrix is created (inserted) in the service
        info_list: t.Sequence[MatrixInfoDTO] = matrix_service.create_by_importation(upload_file, is_json=json_format)

        # Then, check the list of created matrices
        assert len(info_list) == 1
        info = info_list[0]

        # A "real" hash value is calculated
        assert info.id, "ID can't be empty"

        # The matrix is saved in the content repository as a TSV file
        bucket_dir = matrix_service.matrix_content_repository.bucket_dir
        content_path = bucket_dir.joinpath(f"{info.id}.tsv")
        actual = load_matrix(InternalMatrixFormat.TSV, content_path, matrix_version=NEW_MATRIX_VERSION)
        if actual.is_empty():
            assert matrix.size == 0
            expected_height = 0
        else:
            assert (actual.to_numpy() == matrix).all()
            expected_height = matrix.shape[0]

            # A matrix object is stored in the database
        with db():
            obj = matrix_service.repo.get(info.id)
            assert obj is not None, f"Missing Matrix object {info.id}"
            assert obj.width == matrix.shape[1]
            assert obj.height == expected_height
            now = current_time()
            assert now - datetime.timedelta(seconds=1) <= obj.created_at <= now

    @with_db_context
    @pytest.mark.parametrize("content_type", ["application/json", "text/plain"])
    def test_create_by_importation__zip_file(self, matrix_service: MatrixService, content_type: str) -> None:
        """
        Create a ZIP file with several matrices, using either a JSON format or a TSV format.
        All matrices of the ZIP file use the same format.
        Check that the matrices are correctly imported.
        """
        # Prepare the matrix data to import
        data_list: list[MatrixType] = [
            TEST_MATRIX,
            [[7, 8, 9, 10, 11], [17, 18, 19, 20, 21], [27, 28, 29, 30, 31]],
            [[]],
        ]
        matrix_list: list[np.ndarray[t.Any, np.dtype[np.float64]]] = [
            np.array(data, dtype=np.float64) for data in data_list
        ]
        if content_type == "application/json":
            # JSON format of the array using the dataframe format
            index_list = [list(range(matrix.shape[0])) for matrix in matrix_list]
            columns_list = [list(range(matrix.shape[1])) for matrix in matrix_list]
            data_list = [matrix.tolist() for matrix in matrix_list]
            content_list = [
                json.dumps({"index": index, "columns": columns, "data": data}).encode("utf-8")
                for index, columns, data in zip(index_list, columns_list, data_list)
            ]
            json_format = True
        else:
            # TSV format of the array (without header)
            content_list = []
            for matrix in matrix_list:
                buffer = io.BytesIO()
                np.savetxt(buffer, matrix, delimiter="\t")
                content_list.append(buffer.getvalue())
            json_format = False

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for i, content in enumerate(content_list):
                suffix = {True: "json", False: "txt"}[json_format]
                zf.writestr(f"matrix-{i:1d}.{suffix}", content)
        buffer.seek(0)

        # Prepare a UploadFile object using the buffer
        upload_file = _create_upload_file(filename="matrices.zip", file=buffer, content_type="application/zip")

        # When matrices are created (inserted) in the service
        info_list: t.Sequence[MatrixInfoDTO] = matrix_service.create_by_importation(upload_file, is_json=json_format)

        # Then, check the list of created matrices
        assert len(info_list) == len(data_list)
        for info, matrix in zip(info_list, matrix_list):
            # A "real" hash value is calculated
            assert info.id, "ID can't be empty"

            # The matrix is saved in the content repository as a TSV file
            bucket_dir = matrix_service.matrix_content_repository.bucket_dir
            content_path = bucket_dir.joinpath(f"{info.id}.tsv")
            actual = load_matrix(InternalMatrixFormat.TSV, content_path, matrix_version=NEW_MATRIX_VERSION)
            if actual.is_empty():
                assert matrix.size == 0
                expected_height = 0
            else:
                assert (actual.to_numpy() == matrix).all()
                expected_height = matrix.shape[0]

            # A matrix object is stored in the database
            with db():
                obj = matrix_service.repo.get(info.id)
                assert obj is not None, f"Missing Matrix object {info.id}"
                assert obj.width == (matrix.shape[1] if matrix.size else 0)
                assert obj.height == expected_height
                now = current_time()
                assert now - datetime.timedelta(seconds=1) <= obj.created_at <= now


def test_dataset_lifecycle() -> None:
    content = Mock()
    repo = Mock()
    dataset_repo = Mock()
    user_service = Mock()

    service = MatrixService(repo, dataset_repo, content, Mock(), Mock(), Mock(), user_service)

    userA = JWTUser(
        id=1,
        type="users",
        impersonator=1,
        groups=[JWTGroup(id="groupA", name="groupA", role=RoleType.READER)],
    )

    userB = JWTUser(
        id=2,
        type="users",
        impersonator=2,
        groups=[JWTGroup(id="groupB", name="groupB", role=RoleType.READER)],
    )

    botA = JWTUser(
        id=3,
        type="bots",
        impersonator=1,
        groups=[JWTGroup(id="groupA", name="groupA", role=RoleType.READER)],
    )

    dataset_info = MatrixDataSetUpdateDTO(
        name="datasetA",
        groups=["groupA"],
        public=True,
    )
    matrices = [
        MatrixInfoDTO(
            id="m1",
            name="A",
        ),
        MatrixInfoDTO(
            id="m2",
            name="B",
        ),
    ]

    user_service.get_group.return_value = Group(id="groupA", name="groupA")
    with current_user_context(userA):
        service.create_dataset(dataset_info, matrices)
    assert dataset_repo.save.call_count == 1
    call = dataset_repo.save.call_args_list[0]
    assert call[0][0].name == "datasetA"
    assert call[0][0].public is True
    assert call[0][0].owner_id == userA.id
    groups = call[0][0].groups
    assert len(groups) == 1
    assert groups[0].id == "groupA"
    assert groups[0].name == "groupA"
    assert call[0][0].matrices == [
        MatrixDataSetRelation(name="A", matrix_id="m1"),
        MatrixDataSetRelation(name="B", matrix_id="m2"),
    ]

    somedate = current_time()
    dataset_repo.query.return_value = [
        MatrixDataSet(
            id="some id",
            name="datasetA",
            public=True,
            owner_id=userA.id,
            owner=Identity(id=userA.id, name="userA", type="users"),
            groups=[Group(id="groupA", name="groupA")],
            created_at=somedate,
            updated_at=somedate,
            matrices=[
                MatrixDataSetRelation(name="A", matrix=Matrix(id="m1")),
                MatrixDataSetRelation(name="B", matrix=Matrix(id="m2")),
            ],
        ),
        MatrixDataSet(
            id="some id 2",
            name="datasetB",
            public=False,
            owner_id=userB.id,
            owner=Identity(id=userB.id, name="userB", type="users"),
            groups=[Group(id="groupB", name="groupB")],
            created_at=somedate,
            updated_at=somedate,
            matrices=[
                MatrixDataSetRelation(name="A", matrix=Matrix(id="m1")),
                MatrixDataSetRelation(name="B", matrix=Matrix(id="m2")),
            ],
        ),
    ]
    with current_user_context(botA):
        res = service.list_datasets("dataset", True)
    dataset_repo.query.assert_called_with("dataset", botA.impersonator)
    assert len(res) == 1
    assert res[0] == MatrixDataSetDTO(
        id="some id",
        name="datasetA",
        public=True,
        owner=UserInfo(id=userA.id, name="userA"),
        groups=[GroupDTO(id="groupA", name="groupA")],
        created_at=str(somedate),
        updated_at=str(somedate),
        matrices=[
            MatrixInfoDTO(name="A", id="m1"),
            MatrixInfoDTO(name="B", id="m2"),
        ],
    )
    with current_user_context(botA):
        service.list_datasets("dataset", False)
    dataset_repo.query.assert_called_with("dataset", None)
    with current_user_context(userB):
        res = service.list_datasets("dataset", False)
    assert len(res) == 2

    with pytest.raises(MatrixDataSetNotFound):
        dataset_repo.get.return_value = None
        with current_user_context(userB):
            service.update_dataset(
                "dataset_id",
                MatrixDataSetUpdateDTO(
                    name="datasetA",
                    groups=["groupA"],
                    public=True,
                ),
            )

    dataset_repo.get.return_value = MatrixDataSet(
        id="some id",
        name="datasetA",
        public=True,
        owner_id=userA.id,
        owner=Identity(id=userA.id, name="userA", type="users"),
        groups=[Group(id="groupA", name="groupA")],
        created_at=somedate,
        updated_at=somedate,
        matrices=[
            MatrixDataSetRelation(name="A", matrix=Matrix(id="m1")),
            MatrixDataSetRelation(name="B", matrix=Matrix(id="m2")),
        ],
    )
    with pytest.raises(UserHasNotPermissionError):
        with current_user_context(userB):
            service.update_dataset(
                "dataset_id",
                MatrixDataSetUpdateDTO(
                    name="datasetA",
                    groups=["groupA"],
                    public=True,
                ),
            )

    user_service.get_group.return_value = Group(id="groupB", name="groupB")
    with current_user_context(botA):
        service.update_dataset(
            "some id",
            MatrixDataSetUpdateDTO(
                name="datasetA bis",
                groups=["groupB"],
                public=False,
            ),
        )

    user_service.get_group.assert_called_with("groupB")

    with current_user_context(userA):
        service.delete_dataset("dataset")
    dataset_repo.delete.assert_called_once()


def test_hashing_method() -> None:
    """
    Non-Regression Test for the hashing method
    It's really important as the whole matrix-store behavior relies on this function
    """
    df = create_polars_dataframe(TEST_MATRIX)
    assert compute_hash(df) == "d73f023a3f852bf2e5c6d836cd36cd930d0091dcba7f778161c707e1c58222b0"

    other_df = create_polars_dataframe(np.array(8760 * [1.0]))
    assert compute_hash(other_df) == "c5c2c006f733e34ed0748a363bc049e58a4e79c35ce592f6f70788c266a89a66"

    assert compute_hash(AGGREGATION_DF) == "fa164563176cb9130c34c5799138f88dd9eb18e8a6054a2f117c58fcf2a8b519"


def test_check_compliance_method() -> None:
    # Success
    df = create_polars_dataframe(TEST_MATRIX)
    check_dataframe_compliance(df)

    df = create_polars_dataframe(np.array(["test"]))
    check_dataframe_compliance(df)

    df = pl.DataFrame([datetime.datetime(2025, 4, 16)])
    check_dataframe_compliance(df)

    # Error

    df = create_polars_dataframe([[b"fake_byte/n"]])
    with pytest.raises(
        MatrixNotSupported,
        match=re.escape(
            "Could not save the matrix: Supported matrix data types are 'number, datetime, string' and you provided Binary"
        ),
    ):
        check_dataframe_compliance(df)


def _create_upload_file(filename: str, file: t.BinaryIO, content_type: str = "") -> UploadFile:
    # `content_type` attribute was replace by a read-ony property in starlette-v0.24.
    headers = Headers(headers={"content-type": content_type})
    # noinspection PyTypeChecker,PyArgumentList
    return UploadFile(filename=filename, file=file, headers=headers)


@with_db_context
@pytest.mark.parametrize("dry_run", [True, False])
def test_synchronize_matrix_store(matrix_service: MatrixService, dry_run: bool) -> None:
    # Ensures when no matrix exist, we return no mismatch
    assert matrix_service.synchronize_matrix_store(dry_run) == {}

    # Create one matrix in DB but not present in the FS.
    now = current_time()
    session = db.session
    matrix_id = str(uuid.uuid4())
    session.add(Matrix(id=matrix_id, width=0, height=0, created_at=now, version=1))
    session.commit()

    # We should return the mismatch
    assert matrix_service.synchronize_matrix_store(dry_run) == {
        matrix_id: MatrixMismatchDTO(database=True, filesystem=False)
    }

    # If `dry_run` is False, we should remove the matrix from DB
    db_content = session.execute(select(Matrix)).fetchall()
    if not dry_run:
        assert db_content == []
    else:
        assert len(db_content) == 1

    # Create one matrix on the FS that also exists in DB
    if not dry_run:
        session.add(Matrix(id=matrix_id, width=0, height=0, created_at=now, version=1))
        session.commit()
    bucket_dir = matrix_service.matrix_content_repository.bucket_dir
    (bucket_dir / f"{matrix_id}.tsv").touch()

    # Asserts no mismatch is returned
    assert matrix_service.synchronize_matrix_store(dry_run) == {}

    # Remove the matrix from DB. Now we have only a matrix existing on the FS.
    # We should return the mismatch
    matrix_service.repo.delete(matrix_id)
    assert matrix_service.synchronize_matrix_store(dry_run) == {
        matrix_id: MatrixMismatchDTO(database=False, filesystem=True)
    }

    # If `dry_run` is False, we should add the matrix in DB
    db_content = session.execute(select(Matrix)).fetchall()
    if dry_run:
        assert db_content == []
    else:
        assert len(db_content) == 1


@with_db_context
@pytest.mark.parametrize("dry_run", [True, False])
def test_synchronize_matrix_store_removes_invalid_files(matrix_service: MatrixService, dry_run: bool) -> None:
    invalid_file = matrix_service.matrix_content_repository.bucket_dir / "invalid_matrix"
    invalid_file.touch()
    invalid_file_with_unknown_suffix = matrix_service.matrix_content_repository.bucket_dir / "invalid_matrix.tmp"
    invalid_file_with_unknown_suffix.touch()

    assert matrix_service.synchronize_matrix_store(dry_run) == {}

    assert invalid_file.exists() is dry_run
    assert invalid_file_with_unknown_suffix.exists() is dry_run


@with_db_context
def test_infer_matrix_characteristics(matrix_service: MatrixService) -> None:
    """Ensures we're able to find a matrix version if we know it's previously calculated hash"""
    content_repo = matrix_service.matrix_content_repository

    # Create a matrix in v2 with values not supported in v1.
    matrix_id = matrix_service.create(AGGREGATION_DF)
    matrix = content_repo.infer_matrix_characteristics(matrix_id)
    assert matrix.version == 2
    assert matrix.height == 14
    assert matrix.width == 124

    # Create a matrix in v2 with values supported in v1.
    df = create_polars_dataframe(TEST_MATRIX)
    matrix_id = matrix_service.create(df)  # Saves the matrix with its headers, so v2.
    matrix = content_repo.infer_matrix_characteristics(matrix_id)
    assert matrix.version == 2
    assert matrix.height == 2
    assert matrix.width == 3

    # Create a matrix in v1
    df = create_polars_dataframe([[1.1, 1.1], [1.1, 1.1]])
    bucket_dir = content_repo.bucket_dir
    matrix_id = compute_hash(df)
    write_dataframe_in_tsv_format(df, bucket_dir / f"{matrix_id}.tsv", headers=False)  # No headers means v1.
    matrix = content_repo.infer_matrix_characteristics(matrix_id)
    assert matrix.version == 1
    assert matrix.height == 2
    assert matrix.width == 2


@with_db_context
def test_create_matrix_files(matrix_service: MatrixService, tmp_path: Path) -> None:
    matrix_service.config = Config(storage=StorageConfig(tmp_dir=tmp_path))
    matrix_id = matrix_service.create(create_polars_dataframe(TEST_MATRIX))
    empty_id = matrix_service.create(pl.DataFrame())
    export_path = tmp_path / "export.zip"

    result = matrix_service.create_matrix_files([matrix_id, empty_id], export_path)

    assert result == str(export_path)
    assert export_path.exists()
    with zipfile.ZipFile(export_path) as zf:
        assert set(zf.namelist()) == {f"matrix-{matrix_id}.txt", f"matrix-{empty_id}.txt"}
        exported = np.loadtxt(io.BytesIO(zf.read(f"matrix-{matrix_id}.txt")), delimiter="\t")
        np.testing.assert_allclose(exported, TEST_MATRIX)
        assert zf.read(f"matrix-{empty_id}.txt") == b""


@with_db_context
def test_create_matrix_files_raises_on_missing_matrix(matrix_service: MatrixService, tmp_path: Path) -> None:
    matrix_service.config = Config(storage=StorageConfig(tmp_dir=tmp_path))
    matrix_id = matrix_service.create(create_polars_dataframe(TEST_MATRIX))
    export_path = tmp_path / "export.zip"

    with pytest.raises(MatrixNotFound):
        matrix_service.create_matrix_files([matrix_id, "missing-matrix-id"], export_path)

    assert not export_path.exists()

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
import pytest

from antarest.core.exceptions import GemsTaxonomyNotFound
from antarest.matrixstore.service import ISimpleMatrixService
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.dao.file.file_study_dao import FileStudyTreeDao
from antarest.study.dao.study_conversion.study_converter import StudyConverter
from antarest.study.model import STUDY_VERSION_10_2
from tests.study.dao.conftest import add_library_file_to_study_dao, check_gems_taxonomy_integrity


def _convert(file_dao: FileStudyTreeDao, db_dao: StudyDao, matrix_service: ISimpleMatrixService) -> None:
    StudyConverter(file_dao, db_dao, STUDY_VERSION_10_2, matrix_service).convert_study_inputs()


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_library_without_taxonomy_file(
    dao_10_2: StudyDao, filestudy_dao_v10_2: FileStudyTreeDao, matrix_service: ISimpleMatrixService
) -> None:
    library = GemsLibrary.model_validate(
        {
            "id": "test_library",
            "taxonomy": "antares_legacy_taxonomy",
            "models": [{"id": "model1", "taxonomy-category": "consumption"}],
        }
    )
    filestudy_dao_v10_2.save_library(library)

    with pytest.raises(
        GemsTaxonomyNotFound,
        match="Taxonomy 'antares_legacy_taxonomy' referenced by library 'test_library' not found inside study",
    ):
        _convert(filestudy_dao_v10_2, dao_10_2, matrix_service)
    assert dao_10_2.get_library() is None
    assert dao_10_2.get_taxonomy() is None


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_valid_library_and_taxonomy(
    dao_10_2: StudyDao, filestudy_dao_v10_2: FileStudyTreeDao, matrix_service: ISimpleMatrixService
) -> None:
    add_library_file_to_study_dao(filestudy_dao_v10_2)
    source_library = filestudy_dao_v10_2.get_library()
    source_taxonomy = filestudy_dao_v10_2.get_taxonomy()
    assert source_library is not None
    assert source_taxonomy is not None

    _convert(filestudy_dao_v10_2, dao_10_2, matrix_service)

    assert dao_10_2.get_library() == source_library
    saved_taxonomy = dao_10_2.get_taxonomy()
    assert saved_taxonomy is not None
    check_gems_taxonomy_integrity(saved_taxonomy)

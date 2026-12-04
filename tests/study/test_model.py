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
Test the database model.
"""

import datetime
import uuid

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, joinedload

from antarest.study.model import Study, StudyTag, Tag, get_last_activity
from tests.helpers import create_study


class TestStudy:
    """
    Test the study model.
    """

    def test_study(self, db_session: Session) -> None:
        """
        Basic test of the `study` table.
        """
        study_id = uuid.uuid4()

        with db_session:
            db_session.add(create_study(id=str(study_id), name="Study 1"))
            db_session.commit()

        with db_session:
            retrieved_study = db_session.query(Study).first()
            assert retrieved_study is not None
            study = retrieved_study
            assert study.id == str(study_id)
            assert study.name == "Study 1"

    def test_index_on_study(self, db_engine: Engine) -> None:
        inspector = inspect(db_engine)
        indexes = inspector.get_indexes("study")
        index_names = {index["name"] for index in indexes}
        assert index_names == {
            "ix_study_archived",
            "ix_study_created_at",
            "ix_study_directory_id",
            "ix_study_folder",
            "ix_study_name",
            "ix_study_owner_id",
            "ix_study_parent_id",
            "ix_study_storage_mode",
            "ix_study_type",
            "ix_study_updated_at",
            "ix_study_version",
        }

    def test_index_on_create_raw_study(self, db_engine: Engine) -> None:
        inspector = inspect(db_engine)
        indexes = inspector.get_indexes("rawstudy")
        index_names = {index["name"] for index in indexes}
        assert index_names == {"ix_rawstudy_workspace", "ix_rawstudy_missing"}

    def test_index_on_create_variant_study(self, db_engine: Engine) -> None:
        inspector = inspect(db_engine)
        indexes = inspector.get_indexes("variantstudy")
        index_names = {index["name"] for index in indexes}
        assert not index_names

    def test_study_tag_relationship(self, db_session: Session) -> None:
        study_id_1 = str(uuid.uuid4())
        study_id_2 = str(uuid.uuid4())
        study_id_3 = str(uuid.uuid4())

        with db_session:
            tag1 = Tag(label="test-tag-1")
            tag2 = Tag(label="test-tag-2")
            db_session.add(create_study(id=study_id_1, name="TestStudyTags1", tags=[tag1, tag2]))
            db_session.add(create_study(id=study_id_2, name="TestStudyTags2", tags=[tag1]))
            db_session.add(create_study(id=study_id_3, name="TestStudyTags3"))
            db_session.commit()

            # verify that when the Study is initialized with tags so would the tables `tag` and `study_tag` be updated
            study_tag_pairs = db_session.query(StudyTag).all()
            tags = db_session.query(Tag).all()
            studies = db_session.query(Study).all()
            assert len(study_tag_pairs) == 3
            assert {e.tag_label for e in study_tag_pairs} == {"test-tag-1", "test-tag-2"}
            assert {e.study_id for e in study_tag_pairs} == {study_id_1, study_id_2}
            assert len(tags) == 2
            assert {tag.label for tag in tags} == {"test-tag-1", "test-tag-2"}
            assert len(studies) == 3
            assert {study.id for study in studies} == {study_id_1, study_id_2, study_id_3}

            # verify that ondelete works for studies
            db_session.query(Study).filter(Study.id == study_id_2).delete()
            db_session.commit()
            study_tag_pairs = db_session.query(StudyTag).all()
            tags = db_session.query(Tag).all()
            studies = db_session.query(Study).all()
            assert len(study_tag_pairs) == 2
            assert {e.tag_label for e in study_tag_pairs} == {"test-tag-1", "test-tag-2"}
            assert {e.study_id for e in study_tag_pairs} == {study_id_1}
            assert len(tags) == 2
            assert {tag.label for tag in tags} == {"test-tag-1", "test-tag-2"}
            assert len(studies) == 2
            assert {study.id for study in studies} == {study_id_1, study_id_3}

            # verify ondelete works for tags
            db_session.query(Tag).filter(Tag.label == "test-tag-2").delete()
            db_session.commit()
            study_tag_pairs = db_session.query(StudyTag).all()
            tags = db_session.query(Tag).all()
            studies = db_session.query(Study).all()
            assert len(study_tag_pairs) == 1
            assert {e.tag_label for e in study_tag_pairs} == {"test-tag-1"}
            assert {e.study_id for e in study_tag_pairs} == {study_id_1}
            assert len(tags) == 1
            assert {tag.label for tag in tags} == {"test-tag-1"}
            assert len(studies) == 2
            assert {study.id for study in studies} == {study_id_1, study_id_3}
            studies = (
                db_session.query(Study)
                .filter(Study.id == study_id_1)
                .options(joinedload(Study.tags))
                .execution_options(populate_existing=True)  # since expire_on_commit=False, needed to force refreshing
                .all()
            )
            assert len(studies) == 1
            assert {study.id for study in studies} == {study_id_1}
            assert {tag.label for tag in studies[0].tags} == {"test-tag-1"}

            # verify updating works
            study = db_session.get(Study, study_id_1)
            assert study is not None
            study.tags = [Tag(label="test-tag-2"), Tag(label="test-tag-3")]
            db_session.merge(study)
            db_session.commit()
            study_tag_pairs = db_session.query(StudyTag).all()
            assert len(study_tag_pairs) == 2
            assert {e.tag_label for e in study_tag_pairs} == {"test-tag-2", "test-tag-3"}
            assert {e.study_id for e in study_tag_pairs} == {study_id_1}

    def test_storage_mode_defaults_to_filesystem(self, db_session: Session) -> None:
        """
        Test that storage_mode defaults to FILESYSTEM for backward compatibility.
        """
        study_id = uuid.uuid4()

        with db_session:
            study = create_study(id=str(study_id), name="Test Storage Mode")
            db_session.add(study)
            db_session.commit()

        with db_session:
            retrieved_study = db_session.query(Study).first()
            assert retrieved_study is not None
            study = retrieved_study
            assert study.storage_mode == "filesystem"

    def test_storage_mode_can_be_database(self, db_session: Session) -> None:
        """
        Test that storage_mode can be explicitly set to DATABASE.
        """
        study_id = uuid.uuid4()

        with db_session:
            from antarest.study.model import StorageMode

            study = create_study(id=str(study_id), name="Test Database Mode")
            study.storage_mode = StorageMode.DATABASE
            db_session.add(study)
            db_session.commit()

        with db_session:
            retrieved_study = db_session.query(Study).first()
            assert retrieved_study is not None
            study = retrieved_study
            assert study.storage_mode == "database"


def test_get_last_activity() -> None:
    older = datetime.datetime(2026, 1, 1)
    newer = datetime.datetime(2026, 6, 1)

    assert get_last_activity(create_study(last_access=older, updated_at=newer)) == newer
    assert get_last_activity(create_study(last_access=newer, updated_at=older)) == newer
    assert get_last_activity(create_study(last_access=newer, updated_at=None)) == newer
    assert get_last_activity(create_study(last_access=None, updated_at=None)) is None

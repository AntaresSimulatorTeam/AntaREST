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
from pydantic import TypeAdapter
from sqlalchemy import ForeignKey, Integer, String, delete, insert, select
from sqlalchemy.orm import Mapped, mapped_column

from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.dbmodel import Base
from antarest.output.model.gems_views import GemsTaxonomyViews

_GEMS_VIEWS_ADAPTER: TypeAdapter[list[GemsTaxonomyViews]] = TypeAdapter(list[GemsTaxonomyViews])


class DbOutputGemsViews(Base):
    """
    Table for storing the GEMS views of an output, as a JSON string.

    Reading them from the output files is costly (every parquet file of the views is scanned),
    and an output never changes once written: they are computed once, then read from here.
    """

    __tablename__ = "output_gems_views"

    study_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("study.id", name="fk_output_gems_views_study_id", ondelete="CASCADE"),
        primary_key=True,
        nullable=False,
    )
    output_id: Mapped[str] = mapped_column(String(), primary_key=True, nullable=False)
    views_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    views: Mapped[str] = mapped_column(String(), nullable=False)


class FileOutputGemsViewsRepository:
    """
    DB data for file output storage: stores the views of GEMS outputs.
    """

    def get_output_gems_views(self, study_id: str, output_id: str) -> list[GemsTaxonomyViews] | None:
        """
        Returns the stored GEMS views of the output, or None if they are not stored.
        """
        stmt = select(DbOutputGemsViews.views).where(
            DbOutputGemsViews.study_id == study_id, DbOutputGemsViews.output_id == output_id
        )
        views = db.session.execute(stmt).scalar_one_or_none()
        return _GEMS_VIEWS_ADAPTER.validate_json(views) if views is not None else None

    def save_output_gems_views(self, study_id: str, output_id: str, views: list[GemsTaxonomyViews]) -> None:
        stmt = insert(DbOutputGemsViews).values(
            study_id=study_id,
            output_id=output_id,
            views_version=1,
            views=_GEMS_VIEWS_ADAPTER.dump_json(views).decode("utf-8"),
        )
        db.session.execute(stmt)
        db.session.commit()

    def delete_output_gems_views(self, study_id: str, output_id: str) -> None:
        stmt = delete(DbOutputGemsViews).where(
            DbOutputGemsViews.study_id == study_id, DbOutputGemsViews.output_id == output_id
        )
        db.session.execute(stmt)
        db.session.commit()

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
from pathlib import Path

import polars as pl
from typing_extensions import override

from antarest.core.exceptions import GemsViewsNotMaterialized, OutputGemsViewsNotFound
from antarest.output.gems.business_views import get_variables_view_matrix, get_view_matrix
from antarest.output.gems.view_export import scan_view
from antarest.output.gems.views_materialization import extract_gems_views
from antarest.output.model.gems_views import GemsTaxonomyViews, GemsVariablesViewMatrix, GemsViewMatrix, GemsViewQuery
from antarest.output.model.output_type import OutputType
from antarest.output.storage.file.outputs_provider import (
    IFileOutputsProvider,
    require_unarchived_output_path,
)
from antarest.output.storage.file.repository import FileOutputGemsViewsRepository
from antarest.output.storage.gems_output_storage import IGemsOutputStorage
from antarest.study.business.model.gems.view import GemsTimeGranularity


class FileGemsOutputStorage(IGemsOutputStorage):
    """
    Reads the results of GEMS outputs stored as files.
    """

    def __init__(self, outputs_provider: IFileOutputsProvider, repository: FileOutputGemsViewsRepository) -> None:
        self._outputs_provider = outputs_provider
        self._repository = repository

    def _require_gems_output_path(self, study_id: str, output_id: str) -> Path:
        output_path = require_unarchived_output_path(self._outputs_provider, study_id, output_id)
        if OutputType.from_output_dir(output_path) != OutputType.GEMS_VIEWS:
            raise OutputGemsViewsNotFound(output_id)
        return output_path

    @override
    def get_gems_views(self, study_id: str, output_id: str) -> list[GemsTaxonomyViews] | None:
        self._require_gems_output_path(study_id, output_id)
        return self._repository.get_output_gems_views(study_id, output_id)

    @override
    def materialize_gems_views(self, study_id: str, output_id: str) -> None:
        output_path = self._require_gems_output_path(study_id, output_id)
        views = extract_gems_views(output_path)
        self._repository.save_output_gems_views(study_id, output_id, views)

    def _require_materialized_gems_views(self, study_id: str, output_id: str) -> tuple[Path, list[GemsTaxonomyViews]]:
        output_path = self._require_gems_output_path(study_id, output_id)
        views = self._repository.get_output_gems_views(study_id, output_id)
        if views is None:
            raise GemsViewsNotMaterialized(output_id)
        return output_path, views

    @override
    def get_gems_view_matrix(
        self,
        study_id: str,
        output_id: str,
        view_id: str,
        time_granularity: GemsTimeGranularity,
        metric_location: str,
        mc_year: int | None,
    ) -> GemsViewMatrix:
        output_path, views = self._require_materialized_gems_views(study_id, output_id)
        return get_view_matrix(output_path, output_id, views, view_id, time_granularity, metric_location, mc_year)

    @override
    def get_gems_variables_view(
        self,
        study_id: str,
        output_id: str,
        view_id: str,
        time_granularity: GemsTimeGranularity,
        metric_location: str,
        metric_id: str,
        breakdown_properties: dict[str, str] | None = None,
    ) -> GemsVariablesViewMatrix:
        output_path, views = self._require_materialized_gems_views(study_id, output_id)
        return get_variables_view_matrix(
            output_path, output_id, views, view_id, time_granularity, metric_location, metric_id, breakdown_properties
        )

    @override
    def scan_gems_view(self, study_id: str, output_id: str, query: GemsViewQuery) -> pl.LazyFrame:
        output_path, views = self._require_materialized_gems_views(study_id, output_id)
        return scan_view(output_path, output_id, views, query)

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
from abc import ABC, abstractmethod

import polars as pl

from antarest.output.model.gems_views import GemsTaxonomyViews, GemsVariablesViewMatrix, GemsViewMatrix, GemsViewQuery
from antarest.study.business.model.gems.view import GemsTimeGranularity


class IGemsOutputStorage(ABC):
    """
    Provides access to the results of GEMS outputs.
    """

    @abstractmethod
    def get_gems_views(self, study_id: str, output_id: str) -> list[GemsTaxonomyViews] | None:
        """
        Returns the materialized GEMS views of the output grouped by taxonomy category, with their available locations.
        Returns None if they have not been materialized yet, see `materialize_gems_views`.
        The output must not be archived.

        Raises:
            OutputNotFound: if the unarchived output does not exist.
            OutputGemsViewsNotFound: if the output does not contain GEMS views.
        """

    @abstractmethod
    def materialize_gems_views(self, study_id: str, output_id: str) -> None:
        """
        Reads the GEMS views from the output and stores them, to be fetched with `get_gems_views`.
        The output must not be archived.

        Raises:
            OutputNotFound: if the unarchived output does not exist.
            OutputGemsViewsNotFound: if the output does not contain GEMS views.
        """

    @abstractmethod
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

        Raises:
            OutputNotFound: if the unarchived output does not exist.
            OutputGemsViewsNotFound: if the output has no GEMS views.
            GemsViewsNotMaterialized: if the GEMS views are not materialized.
            GemsViewNotFound: if there is no view with this id.
            GemsViewMatrixNotFound: if there is no such pattern, location or file.
            InvalidGemsViewData: if the view file is invalid.
        """

    @abstractmethod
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
        """
        Returns a GEMS view as a matrix for all Monte Carlo years for a pair (metric_id, metric_location)

        Raises:
            OutputNotFound: if the unarchived output does not exist.
            OutputGemsViewsNotFound: if the output has no GEMS views.
            GemsViewsNotMaterialized: if the GEMS views are not materialized.
            GemsViewNotFound: if there is no view with this id.
            GemsViewMatrixNotFound: if there is no such pattern, location or file.
            InvalidGemsViewData: if the view file is invalid.
        """

    @abstractmethod
    def scan_gems_view(self, study_id: str, output_id: str, query: GemsViewQuery) -> pl.LazyFrame:
        """
        Returns the rows of a GEMS view answering the query, unread.

        Raises:
            OutputNotFound: if the unarchived output does not exist.
            OutputGemsViewsNotFound: if the output has no GEMS views.
            GemsViewsNotMaterialized: if the GEMS views are not materialized.
            GemsViewNotFound: if there is no view with this id.
            GemsViewMatrixNotFound: if there is no such pattern or file.
        """

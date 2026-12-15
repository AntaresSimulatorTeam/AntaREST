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
from collections.abc import Iterator, Sequence
from http import HTTPStatus

import pandas as pd
import polars as pl
from fastapi import HTTPException

from antarest.output.filestudy.model import QueryFileType
from antarest.output.model import MatrixAggregationResultDTO, OutputVariablesList, StudyDownloadDTO
from antarest.output.model.download import MatrixIndex
from antarest.study.model import MatrixFrequency
from antarest.study.storage.rawstudy.model.filesystem.root.output.simulation.mode.mcall.digest import DigestUI


class DigestNotFoundError(HTTPException):
    def __init__(self, study_id: str, output_id: str):
        super().__init__(HTTPStatus.NOT_FOUND, f"Digest file not found for study {study_id} and output {output_id}")


class ILegacyOutputStorage(ABC):
    """
    Provides access to the results of legacy (antares-solver) outputs.
    """

    @abstractmethod
    def get_digest(self, study_id: str, output_id: str) -> DigestUI:
        """
        Digest of the output.

        Raises:
            DigestNotFoundError: if digest data is absent
        """

    @abstractmethod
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

    @abstractmethod
    def aggregate_output_data(
        self,
        study_id: str,
        output_id: str,
        query_file: QueryFileType,
        frequency: MatrixFrequency,
        ids_to_consider: Sequence[str],
        columns_names: Sequence[str],
        mc_years: Sequence[int] | None = None,
    ) -> Iterator[pl.DataFrame]:
        """
        Aggregates output data based on several filtering conditions, as a stream of dataframes.
        """

    @abstractmethod
    def get_variables_list(self, study_id: str, output_id: str) -> OutputVariablesList:
        """
        Get variables list of this output.
        """

    @abstractmethod
    def get_matrix_as_dataframe(
        self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
    ) -> pd.DataFrame:
        """
        Parses a matrix from a given url and returns it as a dataframe
        """

    @abstractmethod
    def get_matrix_aggregation_result(
        self, study_id: str, output_id: str, data_selection: StudyDownloadDTO
    ) -> MatrixAggregationResultDTO:
        """
        Deprecated feature: returns some output data as a possibly large in-memory model.
        Just another view of the underlying output data, still used by some clients of the API.
        """

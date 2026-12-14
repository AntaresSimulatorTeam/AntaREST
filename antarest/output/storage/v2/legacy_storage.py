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
from collections.abc import Iterator, Sequence
from pathlib import Path

import pandas as pd
import polars as pl
from typing_extensions import override

from antarest.core.exceptions import OutputAggregationError, OutputNotFound
from antarest.output.filestudy.model import QueryFileType
from antarest.output.model import MatrixAggregationResultDTO, OutputVariablesList, StudyDownloadDTO
from antarest.output.model.download import MatrixIndex
from antarest.output.storage.legacy_output_storage import ILegacyOutputStorage
from antarest.output.storage.v2.repository import DbOutputMetadataV2, OutputV2Repository
from antarest.output.storage.v2.variables_storage import parquet_output_dir, read_output_from_parquet
from antarest.study.model import MatrixFrequency
from antarest.study.storage.rawstudy.model.filesystem.root.output.simulation.mode.mcall.digest import DigestUI
from antarest.study.storage.utils import SimulationRangeDefinition, get_matrix_index


def require_metadata(repository: OutputV2Repository, study_id: str, output_name: str) -> DbOutputMetadataV2:
    metadata = repository.get_output_metadata(study_id, output_name)
    if metadata is None:
        raise OutputNotFound(f"Output {output_name} does not exist.")
    return metadata


def _db_metadata_to_simulation_range(metadata: DbOutputMetadataV2) -> SimulationRangeDefinition:
    return SimulationRangeDefinition(
        starting_month=metadata.start_month,
        january_1st_weekday=metadata.january_first_weekday,
        leap_year=metadata.leap_year,
        start_day=metadata.start_day,
        end_day=metadata.end_day,
        first_weekday=metadata.first_weekday,
    )


class V2LegacyOutputStorage(ILegacyOutputStorage):
    """
    Reads the results of legacy outputs from the database and the parquet files of the V2 storage.
    """

    def __init__(self, repository: OutputV2Repository, variables_dir: Path) -> None:
        self._repository = repository
        self._variables_dir = variables_dir

    @override
    def get_digest(self, study_id: str, output_id: str) -> DigestUI:
        # TODO: at import time, extract and dave either as file or in DB
        raise NotImplementedError()

    @override
    def get_variables_list(self, study_id: str, output_id: str) -> OutputVariablesList:
        """
        Get variables list of this output.
        """
        result = self._repository.get_output_variables_list(study_id, output_id)
        if not result:
            raise ValueError(f"Variables list not found for output {study_id}/{output_id}.")
        return result

    @override
    def get_output_time_index(self, study_id: str, output_id: str, frequency: MatrixFrequency) -> MatrixIndex:
        metadata = require_metadata(self._repository, study_id, output_id)
        simulation_range = _db_metadata_to_simulation_range(metadata)
        return get_matrix_index(simulation_range, is_output=True, level=frequency)

    @override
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
        target_dir = parquet_output_dir(self._variables_dir, study_id, output_id)
        has_data = False
        for batch in read_output_from_parquet(
            target_dir, query_file, frequency, ids_to_consider, columns_names, mc_years
        ):
            if batch.is_empty():
                continue
            has_data = True
            yield batch

        if not has_data:
            raise OutputAggregationError(output_id, "No output data matching the criteria were found")

    @override
    def get_matrix_as_dataframe(
        self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
    ) -> pd.DataFrame:
        # todo: implement this
        raise NotImplementedError()

    @override
    def get_matrix_aggregation_result(
        self, study_id: str, output_id: str, data_selection: StudyDownloadDTO
    ) -> MatrixAggregationResultDTO:
        raise NotImplementedError()

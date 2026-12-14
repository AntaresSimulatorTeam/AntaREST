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
import tempfile
import zipfile
from collections.abc import Iterator, Sequence
from pathlib import Path

import pandas as pd
import polars as pl
from typing_extensions import override

from antarest.core.config import Config
from antarest.output.filestudy.aggregation import AggregatorManager
from antarest.output.filestudy.download import build_matrix_aggregation_result
from antarest.output.filestudy.matrixfiles import get_start_column, parse_output_file_as_pandas_dataframe
from antarest.output.filestudy.model import QueryFileType, find_mode_dir
from antarest.output.filestudy.variables import extract_variables_list
from antarest.output.model import MatrixAggregationResultDTO, OutputVariablesList, StudyDownloadDTO
from antarest.output.model.download import MatrixIndex
from antarest.output.storage.file.outputs_provider import (
    IFileOutputsProvider,
    get_archived_output_path,
    get_output_path,
    is_output_archived,
)
from antarest.output.storage.file.repository import FileOutputVariablesRepository
from antarest.output.storage.legacy_output_storage import DigestNotFoundError, ILegacyOutputStorage
from antarest.study.business.model.config.general_model import Mode
from antarest.study.model import MatrixFrequency
from antarest.study.storage.rawstudy.model.filesystem.config.files import parse_single_output
from antarest.study.storage.rawstudy.model.filesystem.root.output.simulation.mode.mcall.digest import (
    DigestSynthesis,
    DigestUI,
)
from antarest.study.storage.utils import get_start_date


class FileLegacyOutputStorage(ILegacyOutputStorage):
    """
    Reads the results of legacy outputs stored in antares-solver file format.
    """

    def __init__(
        self, outputs_provider: IFileOutputsProvider, config: Config, repository: FileOutputVariablesRepository
    ) -> None:
        self._outputs_provider = outputs_provider
        self._config = config
        self._repository = repository

    @override
    def get_digest(self, study_id: str, output_id: str) -> DigestUI:
        """
        Digest of the output.
        """
        outputs_root = self._outputs_provider.get_outputs(study_id).outputs_path

        # First, handle the case where the output is archived
        if is_output_archived(outputs_root, output_id):
            output = parse_single_output(outputs_root, output_id)
            if not output.synthesis:
                raise DigestNotFoundError(study_id, output_id)
            mode_dir_name = "adequacy" if output.mode == Mode.ADEQUACY else "economy"
            archive_path = get_archived_output_path(outputs_root, output_id)
            with tempfile.TemporaryDirectory(dir=self._config.storage.tmp_dir) as tmpdir:
                tmp_dir = Path(tmpdir)
                with zipfile.ZipFile(archive_path) as zip_obj:
                    try:
                        zip_obj.extract(f"{mode_dir_name}/mc-all/grid/digest.txt", tmp_dir)
                    except KeyError:
                        raise DigestNotFoundError(study_id, output_id)

                return DigestSynthesis.parse_file_for_ui(tmp_dir / mode_dir_name / "mc-all" / "grid" / "digest.txt")

        # Then handle the nominal case where the output is not archived
        output_path = outputs_root / output_id
        mode_dir = find_mode_dir(output_path)
        file_path = mode_dir / "mc-all" / "grid" / "digest.txt"
        if not file_path.exists():
            raise DigestNotFoundError(study_id, output_id)
        return DigestSynthesis.parse_file_for_ui(file_path)

    @override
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
        outputs_path = self._outputs_provider.get_outputs(study_id).outputs_path
        return get_start_date(None, outputs_path / output_id, frequency)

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
        study_outputs = self._outputs_provider.get_outputs(study_id)
        aggregator_manager = AggregatorManager(
            get_output_path(study_outputs.outputs_path, output_id),
            query_file,
            frequency,
            ids_to_consider,
            columns_names,
            mc_years,
        )
        return aggregator_manager.aggregate_output_data()

    @override
    def get_variables_list(self, study_id: str, output_id: str) -> OutputVariablesList:
        study_outputs = self._outputs_provider.get_outputs(study_id)

        output_variables = self._repository.get_output_variables_list(study_id, output_id)
        if output_variables:
            return output_variables

        # Fetches the data from stored output
        output_dir = get_output_path(study_outputs.outputs_path, output_id)
        model = extract_variables_list(output_dir)

        # Save the model inside DB for next calls
        self._repository.save_output_variables_list(study_id, output_id, model)

        return model

    @override
    def get_matrix_as_dataframe(
        self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
    ) -> pd.DataFrame:
        study_outputs = self._outputs_provider.get_outputs(study_id)
        output_dir = get_output_path(study_outputs.outputs_path, output_id)

        file_path = _build_matrix_file_path(output_dir, url)
        first_column = get_start_column(frequency)
        return parse_output_file_as_pandas_dataframe(file_path, first_column)

    @override
    def get_matrix_aggregation_result(
        self, study_id: str, output_id: str, data_selection: StudyDownloadDTO
    ) -> MatrixAggregationResultDTO:

        study_outputs = self._outputs_provider.get_outputs(study_id)
        output_dir = get_output_path(study_outputs.outputs_path, output_id)
        return build_matrix_aggregation_result(output_dir, data_selection)


def _build_matrix_file_path(output_dir: Path, url: list[str]) -> Path:
    """
    Because the `OutputSimulationLinks` class modifies the url for links, we cannot simply use the url as is.
    As we assume the user asked for a matrix, the possible link paths look like this:
    - mc-all/links/...
    - mc-ind/00001/links/...
    """
    try:
        if url[1] == "mc-all" and url[2] == "links":
            new_url = url[:3] + [f"{url[3]} - {url[4]}"] + url[5:]
        elif url[1] == "mc-ind" and url[3] == "links":
            new_url = url[:4] + [f"{url[4]} - {url[5]}"] + url[6:]
        else:
            new_url = url
        return output_dir.joinpath("/".join(new_url)).with_suffix(".txt")

    except Exception as e:
        raise ValueError(f"Failed to fetch output matrix for path `{url}`") from e

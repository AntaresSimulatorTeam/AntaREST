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
import pytest
from polars.testing import assert_frame_equal

from antarest.core.exceptions import OutputAggregationError, OutputNotFound, OutputSubFolderNotFound
from antarest.output.filestudy.aggregation import (
    _build_column_matcher,
    _transform_output_file_data,
    aggregate_output_data,
)
from antarest.output.filestudy.iteration import OutputFile, OutputFileData, OutputFileMetadata
from antarest.output.filestudy.model import (
    MCAllAreasQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
    MCRoot,
    OutputDataFrame,
    QueryFileType,
    VariableDescription,
)
from antarest.study.model import MatrixFrequency


def _make_file_data(
    *,
    df: pl.DataFrame,
    headers: tuple[VariableDescription, ...],
    year: int | str,
    file_type: QueryFileType,
    element_id: str,
    frequency: MatrixFrequency = MatrixFrequency.HOURLY,
) -> OutputFileData:
    metadata = OutputFileMetadata(
        year=year if isinstance(year, int) else "mc-all",
        file_type=file_type,
        frequency=frequency,
        element_id=element_id,
    )
    return OutputFileData(
        file=OutputFile(metadata=metadata, path=Path("dummy.txt")),
        data=OutputDataFrame(data=df, headers=headers),
    )


def test_transform_values_mc_ind_exact_case_insensitive_filter() -> None:
    file_data = _make_file_data(
        df=pl.DataFrame({"c0": [10.0, 20.0], "c1": [1, 2], "c2": [3.0, 4.0]}),
        headers=(
            VariableDescription(name="OP. COST", unit="Euro", statistic_type=None),
            VariableDescription(name="NODU", unit=None, statistic_type=None),
            VariableDescription(name="OV. COST", unit="Euro", statistic_type=None),
        ),
        year=2,
        file_type=MCIndAreasQueryFile.VALUES,
        element_id="fr",
    )

    # "cost" must NOT match "OP. COST" in mc-ind (exact match only), while "nodu" matches "NODU".
    matcher = _build_column_matcher(["cost", "nodu"], MCRoot.MC_IND)
    actual = _transform_output_file_data(file_data, matcher)

    expected = pl.DataFrame(
        {
            "area": ["fr", "fr"],
            "mcYear": pl.Series([2, 2], dtype=pl.Int32),
            "timeId": pl.Series([1, 2], dtype=pl.UInt32),
            "NODU": [1, 2],
        }
    )
    assert_frame_equal(actual, expected)


def test_transform_values_mc_all_substring_filter() -> None:
    file_data = _make_file_data(
        df=pl.DataFrame({"c0": [1.0, 2.0], "c1": [0.5, 0.5], "c2": [9.0, 8.0]}),
        headers=(
            VariableDescription(name="OP. COST", unit="Euro", statistic_type="EXP"),
            VariableDescription(name="OP. COST", unit="Euro", statistic_type="std"),
            VariableDescription(name="LOAD", unit="MWh", statistic_type="EXP"),
        ),
        year="mc-all",
        file_type=MCAllAreasQueryFile.VALUES,
        element_id="de",
    )

    matcher = _build_column_matcher(["op. cost"], MCRoot.MC_ALL)
    actual = _transform_output_file_data(file_data, matcher)

    expected = pl.DataFrame(
        {
            "area": ["de", "de"],
            "timeId": pl.Series([1, 2], dtype=pl.UInt32),
            "OP. COST EXP": [1.0, 2.0],
            "OP. COST STD": [0.5, 0.5],
        }
    )
    assert_frame_equal(actual, expected)


def test_transform_values_no_matching_columns_preserves_time_ids() -> None:
    file_data = _make_file_data(
        df=pl.DataFrame({"c0": [10.0, 20.0, 30.0]}),
        headers=(VariableDescription(name="FLOW LIN.", unit="MWh", statistic_type=None),),
        year=1,
        file_type=MCIndLinksQueryFile.VALUES,
        element_id="de - fr",
    )

    matcher = _build_column_matcher(["nonexistent"], MCRoot.MC_IND)
    actual = _transform_output_file_data(file_data, matcher)

    expected = pl.DataFrame(
        {
            "link": ["de - fr", "de - fr", "de - fr"],
            "mcYear": pl.Series([1, 1, 1], dtype=pl.Int32),
            "timeId": pl.Series([1, 2, 3], dtype=pl.UInt32),
        }
    )
    assert_frame_equal(actual, expected)


def test_transform_details_reshapes_clusters_and_handles_missing_and_mixed_dtypes() -> None:
    # Cluster "b" has an integer MWh column and lacks "NODU"; cluster "a" has float MWh and int NODU.
    file_data = _make_file_data(
        df=pl.DataFrame({"c0": [1, 2], "c1": [1.5, 2.5], "c2": [10, 20]}),
        headers=(
            VariableDescription(name="b", unit="MWh", statistic_type=None),
            VariableDescription(name="a", unit="MWh", statistic_type=None),
            VariableDescription(name="a", unit="NODU", statistic_type=None),
        ),
        year=3,
        file_type=MCIndAreasQueryFile.DETAILS,
        element_id="es",
    )

    matcher = _build_column_matcher([], MCRoot.MC_IND)
    actual = _transform_output_file_data(file_data, matcher)

    expected = pl.DataFrame(
        {
            "area": ["es", "es", "es", "es"],
            "cluster": ["a", "b", "a", "b"],
            "mcYear": pl.Series([3, 3, 3, 3], dtype=pl.Int32),
            "timeId": pl.Series([1, 1, 2, 2], dtype=pl.UInt32),
            "MWh": [1.5, 1.0, 2.5, 2.0],
            "NODU": [10.0, None, 20.0, None],
        }
    )
    assert_frame_equal(actual, expected)


def test_transform_details_no_matching_columns_and_empty_clusters() -> None:
    file_data = _make_file_data(
        df=pl.DataFrame({"c0": [1.0, 2.0], "c1": [3.0, 4.0]}),
        headers=(
            VariableDescription(name="c_2", unit="MWh", statistic_type="EXP"),
            VariableDescription(name="c_1", unit="MWh", statistic_type="EXP"),
        ),
        year="mc-all",
        file_type=MCAllAreasQueryFile.DETAILS,
        element_id="fr",
    )

    matcher = _build_column_matcher(["missing"], MCRoot.MC_ALL)
    actual = _transform_output_file_data(file_data, matcher)

    expected = pl.DataFrame(
        {
            "area": ["fr", "fr", "fr", "fr"],
            "cluster": ["c_1", "c_2", "c_1", "c_2"],
            "timeId": pl.Series([1, 1, 2, 2], dtype=pl.UInt32),
        }
    )
    assert_frame_equal(actual, expected)

    empty_file_data = _make_file_data(
        df=pl.DataFrame(),
        headers=(),
        year="mc-all",
        file_type=MCAllAreasQueryFile.DETAILS,
        element_id="fr",
    )
    empty_actual = _transform_output_file_data(empty_file_data, matcher)
    assert empty_actual.columns == ["area", "cluster", "timeId"]
    assert empty_actual.height == 0


def test_aggregate_output_data_errors(tmp_path: Path) -> None:
    missing_output = tmp_path / "missing-output"
    with pytest.raises(OutputNotFound):
        aggregate_output_data(missing_output, MCIndAreasQueryFile.VALUES, MatrixFrequency.HOURLY, [], [])

    empty_output = tmp_path / "empty-output"
    empty_output.mkdir()
    with pytest.raises(OutputSubFolderNotFound):
        aggregate_output_data(empty_output, MCIndAreasQueryFile.VALUES, MatrixFrequency.HOURLY, [], [])

    no_mc_all_output = tmp_path / "no-mc-all"
    (no_mc_all_output / "economy" / "mc-ind").mkdir(parents=True)
    with pytest.raises(OutputSubFolderNotFound):
        aggregate_output_data(no_mc_all_output, MCAllAreasQueryFile.VALUES, MatrixFrequency.HOURLY, [], [])

    with pytest.raises(OutputAggregationError):
        aggregate_output_data(no_mc_all_output, MCIndAreasQueryFile.VALUES, MatrixFrequency.HOURLY, [], [])


def test_aggregate_output_data_real_files_deterministic_order() -> None:
    output_dir = Path(__file__).parent / "data" / "20260810-1420eco-thermal_groups"
    frames = list(
        aggregate_output_data(
            output_dir,
            MCIndAreasQueryFile.VALUES,
            MatrixFrequency.MONTHLY,
            ids_to_consider=["fr", "es"],
            columns_names=["CO2 EMIS."],
            mc_years=[2, 1],
        )
    )

    assert len(frames) == 4
    keys = [(df["mcYear"][0], df["area"][0]) for df in frames]
    assert keys == [(1, "es"), (1, "fr"), (2, "es"), (2, "fr")]
    for df in frames:
        assert df.columns == ["area", "mcYear", "timeId", "CO2 EMIS."]

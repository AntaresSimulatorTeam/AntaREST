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
import logging
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import TypeAlias

import polars as pl

from antarest.core.exceptions import MCRootNotHandled, OutputAggregationError, OutputNotFound
from antarest.output.filestudy.iteration import OutputFileData, OutputFileMetadata, select_files
from antarest.output.filestudy.model import (
    MCYEAR_COL,
    TIME_ID_COL,
    MCAllAreasQueryFile,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
    MCRoot,
    OutputDataFrame,
    QueryFileType,
    VariableDescription,
)
from antarest.study.model import MatrixFrequency

# noinspection SpellCheckingInspection
AREA_COL = "area"
"""Column name for the area."""
LINK_COL = "link"
"""Column name for the link."""
CLUSTER_ID_COL = "cluster"
"""Column name for the cluster id."""

_DETAILS_QUERY_FILES: frozenset[QueryFileType] = frozenset(
    {
        MCIndAreasQueryFile.DETAILS,
        MCAllAreasQueryFile.DETAILS,
        MCIndAreasQueryFile.DETAILS_ST_STORAGE,
        MCAllAreasQueryFile.DETAILS_ST_STORAGE,
        MCIndAreasQueryFile.DETAILS_RES,
        MCAllAreasQueryFile.DETAILS_RES,
    }
)

ColumnPredicate: TypeAlias = Callable[[str], bool]

logger = logging.getLogger(__name__)


def _is_details_file(query_file: QueryFileType) -> bool:
    return query_file in _DETAILS_QUERY_FILES


def _mc_root_for(query_file: QueryFileType) -> MCRoot:
    match query_file:
        case MCIndAreasQueryFile() | MCIndLinksQueryFile():
            return MCRoot.MC_IND
        case MCAllAreasQueryFile() | MCAllLinksQueryFile():
            return MCRoot.MC_ALL
        case _:
            raise MCRootNotHandled(f"Unknown Monte Carlo root for query file: {query_file}")


def _element_column_for(query_file: QueryFileType) -> str:
    match query_file:
        case MCIndAreasQueryFile() | MCAllAreasQueryFile():
            return AREA_COL
        case MCIndLinksQueryFile() | MCAllLinksQueryFile():
            return LINK_COL
        case _:
            raise ValueError(f"Unknown query file type: {query_file}")


def _build_column_matcher(columns_names: Sequence[str], mc_root: MCRoot) -> ColumnPredicate:
    patterns = tuple(c.lower() for c in columns_names)
    if not patterns:
        return lambda _col: True
    if mc_root == MCRoot.MC_ALL:
        return lambda col: any(pattern in col.lower() for pattern in patterns)
    if mc_root == MCRoot.MC_IND:
        pattern_set = frozenset(patterns)
        return lambda col: col.lower() in pattern_set
    raise MCRootNotHandled(f"Unknown Monte Carlo root: {mc_root}")


def _reshape_values_dataframe(
    output_data: OutputDataFrame[VariableDescription],
    matches_column: ColumnPredicate,
) -> pl.DataFrame:
    df = output_data.data
    selected_columns = tuple(
        pl.col(raw_col).alias(col_name)
        for raw_col, header in zip(df.columns, output_data.headers)
        if matches_column(col_name := header.normal_repr())
    )
    return df.select(
        pl.int_range(1, df.height + 1, dtype=pl.UInt32).alias(TIME_ID_COL),
        *selected_columns,
    )


def _reshape_details_dataframe(
    output_data: OutputDataFrame[VariableDescription],
    matches_column: ColumnPredicate,
) -> pl.DataFrame:
    """
    Normalizes a details file from wide `(cluster, variable)` columns into
    `[cluster, timeId, *variables]` with one row per `(timeId, cluster)`.
    """
    df = output_data.data
    column_lookup: Mapping[tuple[str, str], str] = {
        (header.name, header.unit_repr()): raw_col for raw_col, header in zip(df.columns, output_data.headers)
    }
    clusters = tuple(sorted({header.name for header in output_data.headers}))
    variables = tuple(
        sorted({var_name for header in output_data.headers if matches_column(var_name := header.unit_repr())})
    )

    if not clusters:
        empty_schema: dict[str, pl.DataType] = {
            CLUSTER_ID_COL: pl.String(),
            TIME_ID_COL: pl.UInt32(),
            **{var: pl.Float64() for var in variables},
        }
        return pl.DataFrame(schema=empty_schema)

    time_id_expr = pl.int_range(1, df.height + 1, dtype=pl.UInt32).alias(TIME_ID_COL)
    cluster_frames = tuple(
        df.select(
            pl.lit(cluster).alias(CLUSTER_ID_COL),
            time_id_expr,
            *(
                pl.col(column_lookup[(cluster, var)]).alias(var)
                if (cluster, var) in column_lookup
                else pl.lit(None, dtype=pl.Float64).alias(var)
                for var in variables
            ),
        )
        for cluster in clusters
    )
    return pl.concat(cluster_frames, how="vertical_relaxed").sort(TIME_ID_COL, CLUSTER_ID_COL)


def _add_file_metadata(df: pl.DataFrame, metadata: OutputFileMetadata) -> pl.DataFrame:
    element_col = _element_column_for(metadata.file_type)
    is_details = _is_details_file(metadata.file_type)

    leading_columns = (
        pl.lit(metadata.element_id).alias(element_col),
        *((pl.col(CLUSTER_ID_COL),) if is_details else ()),
        *((pl.lit(metadata.year, dtype=pl.Int32).alias(MCYEAR_COL),) if isinstance(metadata.year, int) else ()),
    )
    remaining = pl.exclude(CLUSTER_ID_COL) if is_details else pl.all()
    return df.select(*leading_columns, remaining)


def _transform_output_file_data(
    file_data: OutputFileData,
    matches_column: ColumnPredicate,
) -> pl.DataFrame:
    reshape = (
        _reshape_details_dataframe if _is_details_file(file_data.file.metadata.file_type) else _reshape_values_dataframe
    )
    reshaped = reshape(file_data.data, matches_column)
    return _add_file_metadata(reshaped, file_data.file.metadata)


def aggregate_output_data(
    output_path: Path,
    query_file: QueryFileType,
    frequency: MatrixFrequency,
    ids_to_consider: Sequence[str],
    columns_names: Sequence[str],
    mc_years: Sequence[int] | None = None,
) -> Iterator[pl.DataFrame]:
    """
    Aggregates the output data of a study and yields one DataFrame per matching output file.
    """
    output_id = output_path.name
    if not output_path.exists():
        raise OutputNotFound(output_id)

    mc_root = _mc_root_for(query_file)
    matches_column = _build_column_matcher(columns_names, mc_root)

    output_files = tuple(sorted(select_files(output_path, query_file, frequency, ids_to_consider, mc_years)))
    if not output_files:
        raise OutputAggregationError(output_id, "No output files matching the criteria were found.")

    logger.info(f"Parsing {len(output_files)} {frequency.value} files to build the aggregated output {output_id}")
    return (_transform_output_file_data(output_file.parse(), matches_column) for output_file in output_files)

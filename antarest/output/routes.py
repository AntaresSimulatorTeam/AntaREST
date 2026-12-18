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
import collections
import logging
from collections.abc import Sequence
from http import HTTPStatus
from io import BytesIO
from pathlib import PurePosixPath
from typing import Annotated, Any, TypeAlias

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from pydantic import TypeAdapter
from starlette.responses import FileResponse, Response

from antarest.core.api_types import Header, Index, SanitizedStr, UuidStr
from antarest.core.files_tree import FilesTree
from antarest.core.filetransfer.model import FileDownloadTaskDTO
from antarest.core.serde.json import to_json
from antarest.core.serde.matrix_export import TableExportFormat
from antarest.core.utils.dict_utils import remove_nones
from antarest.core.utils.web import APITag
from antarest.dependencies import OutputServiceDep, TmpExportFileDep, auth_required
from antarest.output.filestudy.model import (
    MCAllAreasQueryFile,
    MCAllLinksQueryFile,
    MCIndAreasQueryFile,
    MCIndLinksQueryFile,
)
from antarest.output.model import (
    OutputVariablesInformation,
    OutputVariablesList,
    OutputVariablesType,
    OutputViewResponse,
)
from antarest.output.model.download import MatrixIndex, StudyDownloadDTO
from antarest.output.model.gems_views import GemsTaxonomyViews, GemsVariablesViewMatrix, GemsViewMatrix, GemsViewQuery
from antarest.output.model.output_id import OutputId
from antarest.output.storage.output_storage import OutputDetails, OutputStorageType
from antarest.output.variable_view.model import OutputItemId
from antarest.study.business.model.gems.view import GemsTimeGranularity
from antarest.study.model import MatrixFrequency
from antarest.study.storage.rawstudy.model.filesystem.root.output.simulation.mode.mcall.digest import DigestUI

logger = logging.getLogger(__name__)

ExportFormatQuery: TypeAlias = Annotated[
    TableExportFormat, Query(alias="format", description="Export format", title="Export Format")
]
TimeGranularity: TypeAlias = Annotated[
    GemsTimeGranularity, Query(description="Time granularity of the aggregation pattern")
]
MetricLocation: TypeAlias = Annotated[
    SanitizedStr, Query(description="Exact `metric_location` value, e.g. `area1_node`")
]
MetricId: TypeAlias = Annotated[SanitizedStr, Query(description="Exact `metric_id` value, e.g. `OV_COST`")]
BreakdownProperties: TypeAlias = Annotated[
    str | None,
    Query(description='Breakdown properties as a JSON object, e.g. `{"name": "cluster X", "technology": "oil"}`'),
]


GEMS_ENDPOINTS_RESPONSES: dict[int | str, dict[str, Any]] = {
    400: {"description": "The output is archived"},
    404: {
        "description": "No such output, aggregation pattern, location, file,"
        " or the views are not materialized (`POST .../gems-views/materialize`)"
    },
    500: {"description": "The view file is invalid"},
}

download_expiration_time_query: Any = Query(
    gt=0,
    lt=1000,
    description="Expiration time for the download file (in minutes)",
)

DEFAULT_DOWNLOAD_EXPIRATION_TIME = 60  # in minutes


def _split_comma_separated_values(value: str, *, default: Sequence[str] = ()) -> Sequence[str]:
    """Split a comma-separated list of values into an ordered set of strings."""
    values = value.split(",") if value else default
    # drop whitespace around values
    values = [v.strip() for v in values]
    # remove duplicates and preserve order (to have a deterministic result for unit tests).
    return list(collections.OrderedDict.fromkeys(values))


def _split_mc_years(value: str) -> list[int]:
    years = _split_comma_separated_values(value)
    if not all(year.isdecimal() and int(year) >= 1 for year in years):
        raise HTTPException(
            status_code=HTTPStatus.UNPROCESSABLE_ENTITY,
            detail=f"Monte Carlo years must be comma-separated integers starting at 1: '{value}'",
        )
    return [int(year) for year in years]


_ITEM_ID_TYPE_ADAPTER: TypeAdapter[OutputItemId] = TypeAdapter(OutputItemId)


def _to_item_id(
    type: OutputVariablesType,
    area_id: str | None = None,
    area_from_id: str | None = None,
    area_to_id: str | None = None,
    thermal_id: str | None = None,
    renewable_id: str | None = None,
    st_storage_id: str | None = None,
) -> OutputItemId:
    return _ITEM_ID_TYPE_ADAPTER.validate_python(
        remove_nones(
            {
                "type": type,
                "area_id": area_id,
                "area_from_id": area_from_id,
                "area_to_id": area_to_id,
                "thermal_id": thermal_id,
                "renewable_id": renewable_id,
                "st_storage_id": st_storage_id,
            }
        )
    )


def _parse_breakdown_properties(breakdown_properties: BreakdownProperties = None) -> dict[str, str] | None:
    if not breakdown_properties:
        return None
    return TypeAdapter(dict[str, str]).validate_json(breakdown_properties)


def create_output_routes() -> APIRouter:
    """
    Endpoint implementation for outputs management
    """
    bp = APIRouter(prefix="/v1", tags=[APITag.study_outputs], dependencies=[Depends(auth_required)])

    # noinspection PyShadowingBuiltins
    @bp.post(
        "/studies/{uuid}/output",
        status_code=HTTPStatus.ACCEPTED,
        summary="Import Output",
    )
    def import_output(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output: UploadFile,
        storage_type: OutputStorageType | None = None,
    ) -> str | None:
        logger.info(f"Importing output for study {uuid}")
        output_id = output_service.import_output(uuid, output.file, storage_type=storage_type)
        return output_id

    # noinspection PyShadowingBuiltins
    @bp.post(
        "/studies/{uuid}/output/{output_id}/_convert",
        status_code=HTTPStatus.OK,
        summary="Convert output to another storage",
    )
    def convert_output(
        output_service: OutputServiceDep, uuid: UuidStr, output_id: OutputId, storage_type: OutputStorageType
    ) -> str | None:
        logger.info(f"Converting output {uuid} / {output_id} to {storage_type} storage")
        output_service.convert_output(uuid, output_id, storage_type)
        return output_id

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/variables",
        summary="Get outputs data variables",
    )
    def output_variables_information(
        output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId
    ) -> OutputVariablesInformation:
        logger.info(f"Fetching whole output of the simulation {output_id} for study {study_id}")
        return output_service.get_output_variables_information(study_id, output_id)

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/export",
        summary="Get outputs data",
    )
    def output_export(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> FileDownloadTaskDTO:
        logger.info(f"Fetching whole output of the simulation {output_id} for study {study_id}")
        return output_service.export_output(study_uuid=study_id, output_uuid=output_id)

    @bp.get(
        "/studies/{uuid}/output/{output_id}/time-index",
        summary="Get time index for output matrices by frequency",
    )
    def get_output_time_index(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        frequency: Annotated[
            MatrixFrequency,
            Query(
                description="Temporal frequency (hourly, daily, weekly, monthly, annual)",
            ),
        ] = MatrixFrequency.HOURLY,
    ) -> MatrixIndex:
        """
        Get the time indexing information (start date, step count, etc.) for output matrices
        at a specific temporal frequency.

        Args:
        - `uuid`: The UUID of the study.
        - `output_id`: The ID of the output simulation.
        - `frequency`: The temporal granularity (hourly, daily, weekly, monthly, or annual).

        Returns:
        - MatrixIndex containing start_date, steps, first_week_size, and level.
        """
        logger.info(f"Getting time index for study '{uuid}', output '{output_id}' at frequency '{frequency}'")
        return output_service.get_output_time_index(uuid, output_id, frequency)

    @bp.post("/studies/{study_id}/outputs/{output_id}/download", summary="Get outputs data")
    def output_download(
        output_service: OutputServiceDep,
        tmp_export_file: TmpExportFileDep,
        study_id: UuidStr,
        output_id: OutputId,
        data: StudyDownloadDTO,
        use_task: Annotated[bool, Query(deprecated=True)] = False,
    ) -> FileResponse:
        logger.info(f"Fetching batch outputs of simulation {output_id} for study {study_id}")

        return output_service.download_outputs(study_id, output_id, data, tmp_export_file)

    @bp.delete(
        "/studies/{study_id}/outputs/{output_id}",
        summary="Delete a simulation output",
    )
    def delete_output(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> None:
        logger.info(f"Deleting output {output_id} from study {study_id}")
        output_service.delete_output(study_id, output_id)

    @bp.post(
        "/studies/{study_id}/outputs/{output_id}/_archive",
        summary="Archive output",
    )
    def archive_output(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> str | None:
        logger.info(f"Archiving of the output {output_id} of the study {study_id}")

        content = output_service.archive_output(study_id, output_id)
        return content

    @bp.post(
        "/studies/{study_id}/outputs/{output_id}/_unarchive",
        summary="Unarchive output",
    )
    def unarchive_output(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> str | None:
        logger.info(f"Unarchiving of the output {output_id} of the study {study_id}")

        content = output_service.unarchive_output(study_id, output_id)
        return content

    @bp.get(
        "/private/studies/{study_id}/outputs/{output_id}/digest-ui",
        summary="Display an output digest file for the front-end",
    )
    def get_digest_file(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> DigestUI:
        logger.info(f"Retrieving the digest file for the output {output_id} of the study {study_id}")
        return output_service.get_digest_file(study_id, output_id)

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/raw-files",
        summary="Fetches the tree structure of all the files of a given output",
        responses={
            400: {"description": "The output is archived"},
            404: {"description": "The output does not exist"},
        },
    )
    def get_output_raw_files(output_service: OutputServiceDep, uuid: UuidStr, output_id: OutputId) -> FilesTree:
        logger.info(f"Fetching raw files tree of the output {output_id} for study {uuid}")
        return output_service.get_raw_files_tree(uuid, output_id)

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/raw-files/content",
        summary="Fetches the content of a given output file",
        responses={
            400: {"description": "The output is archived"},
            404: {"description": "The output or the file does not exist"},
        },
    )
    def get_output_raw_file_content(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        path: Annotated[SanitizedStr, Query(description="Path of the file, relative to the output root")],
    ) -> Response:
        logger.info(f"Fetching raw file '{path}' of the output {output_id} for study {uuid}")
        content = output_service.read_raw_file(uuid, output_id, PurePosixPath(path))
        return Response(content=content, media_type="application/octet-stream")

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/gems-views",
        summary="Fetches the GEMS views of a given output, with their available locations",
        response_model=list[GemsTaxonomyViews],
        responses={
            400: {"description": "The output is archived"},
            404: {"model": OutputViewResponse},
        },
    )
    def get_output_gems_views(
        output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId
    ) -> list[GemsTaxonomyViews] | Response:
        """
        Fetches the GEMS views of a given output.
        If the views do not exist in DB yet, returns an HTTP 404 response.
        The user will have to use the endpoint `POST /gems-views/materialize` first.
        """
        logger.info(f"Fetching GEMS views of the output {output_id} for study {study_id}")
        views = output_service.get_gems_views(study_id, output_id)
        if isinstance(views, OutputViewResponse):
            return Response(status_code=404, content=to_json(views), media_type="application/json")
        return views

    @bp.post(
        "/studies/{study_id}/outputs/{output_id}/gems-views/materialize",
        summary="Materialize the GEMS views of a given output",
        responses={
            400: {"description": "The output is archived"},
            404: {"description": "The output does not exist or does not contain GEMS views"},
            417: {"description": "The GEMS views are already materialized"},
        },
    )
    def materialize_output_gems_views(output_service: OutputServiceDep, study_id: UuidStr, output_id: OutputId) -> str:
        """
        Materializes the GEMS views of a given output.
        If the views are already registered in DB, raise an HTTP Conflict error.
        The user should use the endpoint `GET /gems-views`.
        """
        logger.info(f"Materializing GEMS views of the output {output_id} for study {study_id}")
        return output_service.materialize_gems_views(study_id, output_id)

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/gems-views/{view_id}/matrix",
        summary="Fetches one location of a GEMS view as a matrix",
        responses=GEMS_ENDPOINTS_RESPONSES,
    )
    def get_gems_view_matrix(
        output_service: OutputServiceDep,
        study_id: UuidStr,
        output_id: OutputId,
        view_id: SanitizedStr,
        time_granularity: TimeGranularity,
        metric_location: MetricLocation,
        mc_year: Annotated[
            int | None,
            Query(
                ge=1,
                description="1-based Monte Carlo year.",
            ),
        ] = None,
    ) -> GemsViewMatrix:
        logger.info(
            f"Fetching GEMS view '{view_id}' matrix (time granularity '{time_granularity}',"
            f" location '{metric_location}', mc_year {mc_year}) of the output {output_id} for study {study_id}"
        )
        return output_service.get_gems_view_matrix(
            study_id, output_id, view_id, time_granularity, metric_location, mc_year
        )

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/gems-views/{view_id}/variables-views/data",
        summary="Fetches the variables view for a given GEMS output and a given configuration",
        responses=GEMS_ENDPOINTS_RESPONSES,
    )
    def get_gems_variables_view(
        output_service: OutputServiceDep,
        study_id: UuidStr,
        output_id: OutputId,
        view_id: SanitizedStr,
        time_granularity: TimeGranularity,
        metric_location: MetricLocation,
        metric_id: MetricId,
        breakdown_properties: BreakdownProperties = None,
    ) -> GemsVariablesViewMatrix:
        logger.info(
            f"Fetching GEMS view '{view_id}' variables-view matrix (time granularity '{time_granularity}',"
            f" location '{metric_location}', metric_id '{metric_id}') of the output {output_id} for study {study_id}"
        )
        parsed_breakdown_properties = _parse_breakdown_properties(breakdown_properties)
        return output_service.get_gems_variable_view(
            study_id, output_id, view_id, time_granularity, metric_location, metric_id, parsed_breakdown_properties
        )

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/gems-views/{view_id}/variables-views/export",
        summary="Exports the variables view for a given GEMS output and a given configuration",
        responses=GEMS_ENDPOINTS_RESPONSES,
    )
    def export_gems_variables_view(
        output_service: OutputServiceDep,
        study_id: UuidStr,
        output_id: OutputId,
        view_id: SanitizedStr,
        time_granularity: TimeGranularity,
        metric_location: MetricLocation,
        metric_id: MetricId,
        breakdown_properties: BreakdownProperties = None,
        export_format: TableExportFormat = TableExportFormat.CSV,
        with_header: Header = True,
        with_index: Index = True,
    ) -> Response:
        parsed_breakdown_properties = _parse_breakdown_properties(breakdown_properties)
        variable_view = output_service.get_gems_variable_view(
            study_id, output_id, view_id, time_granularity, metric_location, metric_id, parsed_breakdown_properties
        )
        buffer = BytesIO()
        df = pd.DataFrame(data=variable_view.data)
        if with_header:
            df.columns = variable_view.columns
        if with_index and variable_view.index.start_date is not None:
            df.index = variable_view.index.as_pandas_timeindex()

        export_format.export_table(df, buffer, with_header=with_header, with_index=with_index)
        return Response(status_code=HTTPStatus.OK, content=buffer.getvalue(), media_type=export_format.media_type)

    @bp.get(
        "/studies/{study_id}/outputs/{output_id}/gems-views/{view_id}/export",
        summary="Export the rows of a GEMS view as a Parquet file",
        responses={
            400: {"description": "The output is archived"},
            404: {
                "description": "No such output, view, aggregation pattern or file,"
                " or the views are not materialized (`POST .../gems-views/materialize`)"
            },
            422: {"description": "The Monte Carlo years are invalid, or selected with `scenario` true"},
        },
    )
    def export_gems_view(
        output_service: OutputServiceDep,
        study_id: UuidStr,
        output_id: OutputId,
        view_id: SanitizedStr,
        time_granularity: Annotated[
            GemsTimeGranularity, Query(description="Time granularity of the aggregation pattern")
        ],
        scenario: Annotated[
            bool,
            Query(
                description="If true, the statistics across Monte Carlo years (pattern with `scenario: true`)."
                " If false, the values per Monte Carlo year (pattern with `scenario: false`)."
            ),
        ] = False,
        metric_locations: Annotated[
            SanitizedStr, Query(description="Exact `metric_location` values to keep, comma-separated. All if empty.")
        ] = "",
        mc_years: Annotated[
            SanitizedStr,
            Query(
                description="1-based Monte Carlo years to keep, comma-separated. All if empty. Not with `scenario` true."
            ),
        ] = "",
        metric_ids: Annotated[
            SanitizedStr, Query(description="Exact `metric_id` values to keep, comma-separated. All if empty.")
        ] = "",
        download_expiration_time: Annotated[int, download_expiration_time_query] = DEFAULT_DOWNLOAD_EXPIRATION_TIME,
    ) -> str:
        """
        Creates a download filled with the rows of a GEMS view, as a Parquet file.
        `scenario_id` is 0-based: the Monte Carlo year `n` matches `scenario_id = n - 1`.

        Returns:
            download id
        """
        logger.info(
            f"Exporting GEMS view '{view_id}' (time granularity '{time_granularity}', scenario {scenario})"
            f" of the output {output_id} for study {study_id}"
        )
        query = GemsViewQuery(
            view_id,
            time_granularity,
            scenario,
            metric_locations=_split_comma_separated_values(metric_locations),
            mc_years=_split_mc_years(mc_years),
            metric_ids=_split_comma_separated_values(metric_ids),
        )
        return output_service.create_gems_view_download(study_id, output_id, query, download_expiration_time)

    @bp.get(
        "/studies/{study_id}/outputs",
        summary="Get global information about a study simulation result",
    )
    def get_outputs(output_service: OutputServiceDep, study_id: UuidStr) -> list[OutputDetails]:
        logger.info(f"Fetching output list for study {study_id}")
        content = output_service.get_output_details(study_id)
        return content

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/aggregate/areas/mc-ind",
        summary="Retrieve Aggregated Areas Raw Data from Study Economy MCs individual Outputs",
    )
    def aggregate_areas_raw_data(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCIndAreasQueryFile,
        frequency: MatrixFrequency,
        mc_years: SanitizedStr = "",
        areas_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
        download_expiration_time: Annotated[int, download_expiration_time_query] = DEFAULT_DOWNLOAD_EXPIRATION_TIME,
    ) -> str:
        # noinspection SpellCheckingInspection
        """
        Create an aggregation of areas raw data

        Parameters:

        - `uuid`: study ID
        - `output_id`: the output ID aka the simulation ID
        - `query_file`: "values", "details", "details-STstorage", "details-res"
        - `frequency`: "hourly", "daily", "weekly", "monthly", "annual"
        - `mc_years`: which Monte Carlo years to be selected. If empty, all are selected (comma separated)
        - `areas_ids`: which areas to be selected. If empty, all are selected (comma separated)
        - `columns_names`: names or regexes (if `query_file` is of type `details`) to select columns (comma separated)
        - `download_expiration_time`: Expiration time for the download file (in minutes).
        - `export_format`: Returned file format (csv by default).

        Returns:
            download id
        """
        logger.info(
            f"Aggregating areas output data for study {uuid}, output {output_id},"
            f"from files '{query_file}-{frequency}.txt'"
        )

        download_name = f"aggregated_output_{uuid}_{output_id}{export_format.suffix}"
        download_log = f"Exporting aggregated output data for study '{uuid}' as {export_format} file"

        return output_service.create_aggregated_output_data_download(
            uuid,
            output_id=output_id,
            query_file=query_file,
            frequency=frequency,
            export_format=export_format,
            columns_names=_split_comma_separated_values(columns_names),
            ids_to_consider=_split_comma_separated_values(areas_ids),
            mc_years=[int(mc_year) for mc_year in _split_comma_separated_values(mc_years)],
            download_name=download_name,
            download_expiration_time_in_minutes=download_expiration_time,
            download_log=download_log,
        )

    @bp.get(
        "/studies/{uuid}/areas/aggregate/mc-ind/{output_id}",
        summary="Retrieve Aggregated Areas Raw Data from Study Economy MCs individual Outputs",
        include_in_schema=False,
    )
    def redirect_aggregate_areas_raw_data(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCIndAreasQueryFile,
        frequency: MatrixFrequency,
        mc_years: SanitizedStr = "",
        areas_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
    ) -> str:
        return aggregate_areas_raw_data(
            output_service, uuid, output_id, query_file, frequency, mc_years, areas_ids, columns_names, export_format
        )

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/aggregate/links/mc-ind",
        summary="Retrieve Aggregated Links Raw Data from Study Economy MCs individual Outputs",
    )
    def aggregate_links_raw_data(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCIndLinksQueryFile,
        frequency: MatrixFrequency,
        mc_years: SanitizedStr = "",
        links_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
        download_expiration_time: Annotated[int, download_expiration_time_query] = DEFAULT_DOWNLOAD_EXPIRATION_TIME,
    ) -> str:
        """
        Create an aggregation of links raw data

        Parameters:

        - `uuid`: study ID
        - `output_id`: the output ID aka the simulation ID
        - `query_file`: "values" (currently the only available option)
        - `frequency`: "hourly", "daily", "weekly", "monthly", "annual"
        - `mc_years`: which Monte Carlo years to be selected. If empty, all are selected (comma separated)
        - `links_ids`: which links to be selected (ex: "be - fr"). If empty, all are selected (comma separated)
        - `columns_names`: names or regexes (if `query_file` is of type `details`) to select columns (comma separated)
        - `download_expiration_time`: Expiration time for the download file (in minutes).
        - `export_format`: Returned file format (csv by default).

        Returns:
            download id
        """
        logger.info(
            f"Aggregating links output data for study {uuid}, output {output_id},"
            f"from files '{query_file}-{frequency}.txt'"
        )

        download_name = f"aggregated_output_{uuid}_{output_id}{export_format.suffix}"
        download_log = f"Exporting aggregated output data for study '{uuid}' as {export_format} file"

        return output_service.create_aggregated_output_data_download(
            uuid,
            output_id=output_id,
            query_file=query_file,
            frequency=frequency,
            export_format=export_format,
            columns_names=_split_comma_separated_values(columns_names),
            ids_to_consider=_split_comma_separated_values(links_ids),
            mc_years=[int(mc_year) for mc_year in _split_comma_separated_values(mc_years)],
            download_name=download_name,
            download_expiration_time_in_minutes=download_expiration_time,
            download_log=download_log,
        )

    @bp.get(
        "/studies/{uuid}/links/aggregate/mc-ind/{output_id}",
        summary="Retrieve Aggregated Links Raw Data from Study Economy MCs individual Outputs",
        include_in_schema=False,
    )
    def redirect_aggregate_links_raw_data(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCIndLinksQueryFile,
        frequency: MatrixFrequency,
        mc_years: SanitizedStr = "",
        links_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
    ) -> str:
        return aggregate_links_raw_data(
            output_service, uuid, output_id, query_file, frequency, mc_years, links_ids, columns_names, export_format
        )

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/aggregate/areas/mc-all",
        summary="Retrieve Aggregated Areas Raw Data from Study Economy MCs All Outputs",
    )
    def aggregate_areas_raw_data__all(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCAllAreasQueryFile,
        frequency: MatrixFrequency,
        areas_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
        download_expiration_time: Annotated[int, download_expiration_time_query] = DEFAULT_DOWNLOAD_EXPIRATION_TIME,
    ) -> str:
        # noinspection SpellCheckingInspection
        """
        Create an aggregation of areas raw data in mc-all

        Parameters:

        - `uuid`: study ID
        - `output_id`: the output ID aka the simulation ID
        - `query_file`: "values", "details", "details-STstorage", "details-res", "id"
        - `frequency`: "hourly", "daily", "weekly", "monthly", "annual"
        - `areas_ids`: which areas to be selected. If empty, all are selected (comma separated)
        - `columns_names`: names or regexes (if `query_file` is of type `details`) to select columns (comma separated)
        - `download_expiration_time`: Expiration time for the download file (in minutes).
        - `export_format`: Returned file format (csv by default).

        Returns:
            download id
        """
        logger.info(
            f"Aggregating areas output data for study {uuid}, output {output_id},"
            f"from files '{query_file}-{frequency}.txt'"
        )

        download_name = f"aggregated_output_{uuid}_{output_id}{export_format.suffix}"
        download_log = f"Exporting aggregated output data for study '{uuid}' as {export_format} file"

        return output_service.create_aggregated_output_data_download(
            uuid,
            output_id=output_id,
            query_file=query_file,
            frequency=frequency,
            export_format=export_format,
            columns_names=_split_comma_separated_values(columns_names),
            ids_to_consider=_split_comma_separated_values(areas_ids),
            download_name=download_name,
            download_expiration_time_in_minutes=download_expiration_time,
            download_log=download_log,
        )

    @bp.get(
        "/studies/{uuid}/areas/aggregate/mc-all/{output_id}",
        summary="Retrieve Aggregated Areas Raw Data from Study Economy MCs All Outputs",
        include_in_schema=False,
    )
    def redirect_aggregate_areas_raw_data__all(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCAllAreasQueryFile,
        frequency: MatrixFrequency,
        areas_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
    ) -> str:
        return aggregate_areas_raw_data__all(
            output_service, uuid, output_id, query_file, frequency, areas_ids, columns_names, export_format
        )

    @bp.get(
        "/studies/{uuid}/outputs/{output_id}/aggregate/links/mc-all",
        summary="Retrieve Aggregated Links Raw Data from Study Economy MC-All Outputs",
    )
    def aggregate_links_raw_data__all(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCAllLinksQueryFile,
        frequency: MatrixFrequency,
        links_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
        download_expiration_time: Annotated[int, download_expiration_time_query] = DEFAULT_DOWNLOAD_EXPIRATION_TIME,
    ) -> str:
        """
        Create an aggregation of links in mc-all

        Parameters:

        - `uuid`: study ID
        - `output_id`: the output ID aka the simulation ID
        - `query_file`: "values", "id"
        - `frequency`: "hourly", "daily", "weekly", "monthly", "annual"
        - `links_ids`: which links to be selected (ex: "be - fr"). If empty, all are selected (comma separated)
        - `columns_names`: names or regexes (if `query_file` is of type `details`) to select columns (comma separated)
        - `download_expiration_time`: Expiration time for the download file (in minutes).
        - `export_format`: Returned file format (csv by default).

        Returns:
            download id
        """
        logger.info(
            f"Aggregating links mc-all data for study {uuid}, output {output_id},"
            f"from files '{query_file}-{frequency}.txt'"
        )

        download_name = f"aggregated_output_{uuid}_{output_id}{export_format.suffix}"
        download_log = (
            f"Aggregate output '{output_id}' data for study '{uuid}' and prepares the output in a {export_format} file."
        )

        return output_service.create_aggregated_output_data_download(
            uuid,
            output_id=output_id,
            query_file=query_file,
            frequency=frequency,
            export_format=export_format,
            columns_names=_split_comma_separated_values(columns_names),
            ids_to_consider=_split_comma_separated_values(links_ids),
            download_name=download_name,
            download_expiration_time_in_minutes=download_expiration_time,
            download_log=download_log,
        )

    @bp.get(
        "/studies/{uuid}/links/aggregate/mc-all/{output_id}",
        summary="Retrieve Aggregated Links Raw Data from Study Economy MC-All Outputs",
        include_in_schema=False,
    )
    def redirect_aggregate_links_raw_data__all(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        query_file: MCAllLinksQueryFile,
        frequency: MatrixFrequency,
        links_ids: SanitizedStr = "",
        columns_names: SanitizedStr = "",
        export_format: ExportFormatQuery = TableExportFormat.CSV,
    ) -> str:
        return aggregate_links_raw_data__all(
            output_service, uuid, output_id, query_file, frequency, links_ids, columns_names, export_format
        )

    @bp.get(
        "/studies/{uuid}/output/{output_id}/variables-list",
        summary="Retrieves the list of variables for a given output",
    )
    def get_output_variables_list(
        output_service: OutputServiceDep, uuid: UuidStr, output_id: OutputId
    ) -> OutputVariablesList:
        return output_service.get_output_variables_list(uuid, output_id)

    @bp.get(
        "/studies/{uuid}/output/{output_id}/variables-views/data",
        summary="Fetches the variables view for a given output and a given configuration",
        responses={
            404: {"model": OutputViewResponse},
            200: {"data": [[4], [5]], "columns": [0, 1]},
        },
    )
    def get_output_variables_view(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        variable_name: SanitizedStr,
        frequency: MatrixFrequency,
        type: OutputVariablesType,
        area_id: SanitizedStr | None = None,
        area_from_id: SanitizedStr | None = None,
        area_to_id: SanitizedStr | None = None,
        thermal_id: SanitizedStr | None = None,
        renewable_id: SanitizedStr | None = None,
        st_storage_id: SanitizedStr | None = None,
    ) -> Response:
        """
        Fetches the variables view for a given output and a given configuration.
        If the view does not exist in DB yet, returns an HTTP 404 response.
        The user will have to use the endpoint `POST /variables-views/materialize` with the same configuration first.
        """
        item_id = _to_item_id(
            type=type,
            area_id=area_id,
            area_from_id=area_from_id,
            area_to_id=area_to_id,
            thermal_id=thermal_id,
            renewable_id=renewable_id,
            st_storage_id=st_storage_id,
        )
        view = output_service.get_output_variables_view(uuid, output_id, item_id, variable_name, frequency)
        if isinstance(view, pd.DataFrame):
            content = view.to_dict(orient="split", index=False)
            return Response(content=to_json(content), media_type="application/json")
        return Response(status_code=404, content=to_json(view), media_type="application/json")

    @bp.get(
        "/studies/{uuid}/output/{output_id}/variables-views/export",
        summary="Export the variables view for a given output and a given configuration in a given format",
    )
    def export_output_variables_view(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        variable_name: SanitizedStr,
        frequency: MatrixFrequency,
        type: OutputVariablesType,
        area_id: SanitizedStr | None = None,
        area_from_id: SanitizedStr | None = None,
        area_to_id: SanitizedStr | None = None,
        thermal_id: SanitizedStr | None = None,
        renewable_id: SanitizedStr | None = None,
        st_storage_id: SanitizedStr | None = None,
        export_format: TableExportFormat = TableExportFormat.CSV,
        with_header: Header = True,
        with_index: Index = True,
    ) -> Response:
        item_id = _to_item_id(
            type=type,
            area_id=area_id,
            area_from_id=area_from_id,
            area_to_id=area_to_id,
            thermal_id=thermal_id,
            renewable_id=renewable_id,
            st_storage_id=st_storage_id,
        )
        view = output_service.get_output_variables_view(uuid, output_id, item_id, variable_name, frequency, with_index)
        if not isinstance(view, pd.DataFrame):
            return Response(status_code=HTTPStatus.NOT_FOUND, content=to_json(view), media_type="application/json")

        buffer = BytesIO()
        export_format.export_table(view, buffer, with_header=with_header, with_index=with_index)
        return Response(status_code=HTTPStatus.OK, content=buffer.getvalue(), media_type=export_format.media_type)

    @bp.post(
        "/studies/{uuid}/output/{output_id}/variables-views/materialize",
        summary="Materialize the variables view for a given output and a given configuration",
    )
    def materialize_output_variables_view(
        output_service: OutputServiceDep,
        uuid: UuidStr,
        output_id: OutputId,
        variable_name: SanitizedStr,
        frequency: MatrixFrequency,
        type: OutputVariablesType,
        area_id: SanitizedStr | None = None,
        area_from_id: SanitizedStr | None = None,
        area_to_id: SanitizedStr | None = None,
        thermal_id: SanitizedStr | None = None,
        renewable_id: SanitizedStr | None = None,
        st_storage_id: SanitizedStr | None = None,
    ) -> str:
        """
        Materializes a variables view for a given output and a given configuration.
        If the view is already registered in DB, raise an HTTP Conflict error.
        The user should use the endpoint `GET /variables-views/data` with the same configuration.
        """
        item_id = _to_item_id(
            type=type,
            area_id=area_id,
            area_from_id=area_from_id,
            area_to_id=area_to_id,
            thermal_id=thermal_id,
            renewable_id=renewable_id,
            st_storage_id=st_storage_id,
        )
        return output_service.materialize_output_variables_view(
            uuid,
            output_id,
            item_id,
            variable_name,
            frequency,
        )

    return bp

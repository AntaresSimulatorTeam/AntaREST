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
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import Field

from antarest.core.api_types import SanitizedStr, UuidStr
from antarest.core.filetransfer.model import FileDownloadTaskDTO
from antarest.core.utils.web import APITag
from antarest.dependencies import ConfigDep, LauncherServiceDep, LoadServiceDep, auth_required
from antarest.launcher.model import (
    JobCreationDTO,
    JobResultDTO,
    LauncherListDTO,
    LauncherLoadDTO,
    LauncherParametersDTO,
    LauncherRuntimeConfig,
    LogType,
    SolverPresets,
    SolverPresetsCreation,
    SolverPresetsUpdate,
)
from antarest.launcher.ssh_client import SlurmError

logger = logging.getLogger(__name__)

DEFAULT_MAX_LATEST_JOBS = 200


def create_launcher_api() -> APIRouter:
    bp = APIRouter(prefix="/v1/launcher", tags=[APITag.launcher], dependencies=[Depends(auth_required)])

    @bp.post(
        "/run/{study_id}",
        summary="Run study",
    )
    def run(
        service: LauncherServiceDep,
        config: ConfigDep,
        study_id: UuidStr,
        launcher: SanitizedStr | None = None,
        launcher_parameters: LauncherParametersDTO = LauncherParametersDTO(),
        solver_presets_id: SanitizedStr | None = None,
        version: SanitizedStr | None = None,
        run_at: Annotated[
            datetime | None,
            Query(
                description=(
                    "ISO-8601 datetime at which to schedule the run. A timezone-aware value is converted"
                    " to UTC, a naive value (no offset) is assumed to already be UTC."
                    " If omitted, the study runs immediately."
                ),
                examples=["2026-07-15T14:30:00Z", "2026-07-15T16:30:00+02:00"],
            ),
        ] = None,
    ) -> JobCreationDTO:
        selected_launcher = launcher if launcher is not None else config.launcher.default
        logger.info(f"Launching study {study_id} on launcher {selected_launcher} with options {launcher_parameters}")

        return JobCreationDTO(
            job_id=service.run_study(
                study_id,
                selected_launcher,
                launcher_parameters,
                solver_presets_id,
                version,
                run_at,
            )
        )

    @bp.get(
        "/jobs",
        summary="Retrieve jobs",
    )
    def get_job(
        service: LauncherServiceDep,
        study: SanitizedStr | None = None,
        filter_orphans: bool = True,
        latest: int | None = None,
    ) -> list[JobResultDTO]:
        logger.info(f"Fetching execution jobs for study {study or '<all>'}")
        return [job.to_dto() for job in service.get_jobs(study, filter_orphans, latest)]

    @bp.get(
        "/jobs/{job_id}/logs",
        summary="Retrieve job logs from job id",
    )
    def get_job_log(
        service: LauncherServiceDep,
        job_id: SanitizedStr,
        log_type: LogType = LogType.STDOUT,
    ) -> str | None:
        logger.info(f"Fetching logs for job {job_id}")
        return service.get_log(job_id, log_type)

    @bp.get(
        "/jobs/{job_id}/output",
        summary="Export job output",
    )
    def export_job_output(service: LauncherServiceDep, job_id: SanitizedStr) -> FileDownloadTaskDTO:
        logger.info(f"Exporting output for job {job_id}")
        return service.download_output(job_id)

    @bp.post(
        "/jobs/{job_id}/kill",
        summary="Kill job",
    )
    def kill_job(
        service: LauncherServiceDep,
        job_id: SanitizedStr,
    ) -> JobResultDTO:
        logger.info(f"Killing job {job_id}")

        return service.kill_job(job_id=job_id).to_dto()

    @bp.get(
        "/jobs/{job_id}",
        summary="Retrieve job info from job id",
    )
    def get_result(service: LauncherServiceDep, job_id: UUID) -> JobResultDTO:
        logger.info(f"Fetching job info {job_id}")
        return service.get_result(job_id).to_dto()

    @bp.get(
        "/jobs/{job_id}/progress",
        summary="Retrieve job progress from job id",
    )
    def get_progress(service: LauncherServiceDep, job_id: SanitizedStr) -> int:
        logger.info(f"Fetching job progress of job {job_id}")
        return int(service.get_launch_progress(job_id))

    @bp.delete(
        "/jobs/{job_id}",
        summary="Remove job",
        responses={204: {"description": "Job removed"}},
    )
    def remove_result(service: LauncherServiceDep, job_id: SanitizedStr) -> None:
        logger.info(f"Removing job {job_id}")
        service.remove_job(job_id)

    @bp.get(
        "/launchers",
        summary="Retrieve configured launchers",
    )
    def get_launchers(service: LauncherServiceDep) -> LauncherListDTO:
        logger.info("Listing launchers")
        return service.get_launchers()

    @bp.get(
        "/load",
        summary="Get the SLURM cluster or local machine load",
    )
    def get_load(service: LoadServiceDep, launcher_id: SanitizedStr | None = None) -> LauncherLoadDTO:
        logger.info("Fetching launcher load")
        try:
            return service.get_load(launcher_id)
        except SlurmError as e:
            logger.warning(e, exc_info=e)
            args = {
                "allocatedCpuRate": 0.0,
                "clusterLoadRate": 0.0,
                "nbQueuedJobs": 0,
                "launcherStatus": f"FAILED: {e}",
            }
            return LauncherLoadDTO(**args)

    @bp.get(
        "/versions",
        summary="Get list of supported solver versions for the specified launcher",
        response_description='List of supported solver versions formatted as "880" for 8.8.',
        deprecated=True,
    )
    def get_solver_versions(
        service: LauncherServiceDep,
        launcher_id: SanitizedStr | None = None,
        solver: Annotated[SanitizedStr | None, Query(deprecated=True)] = None,
    ) -> Annotated[list[str], Field(examples=[["820", "880", "920"]])]:
        """
        Get list of supported solver versions for the specified launcher.

        **DEPRECATED**: Use GET /launchers instead, which includes versions for each launcher.

        Args:
           launcher_id: ID of the considered launcher. If no launcher is specified, returns solvers
                        of the default launcher.
        """
        launcher_id = launcher_id or solver
        launcher_msg = f"launcher '{launcher_id}'" if launcher_id else "default launcher"
        logger.info(f"Fetching the list of solver versions for {launcher_msg}")
        solver_versions = service.get_solver_versions(launcher_id)
        return [f"{v:ddd}" for v in solver_versions]  # For backward compatibility

    @bp.post(
        "/solver-presets",
        summary="Create new solver presets",
    )
    def create_solver_presets(
        service: LauncherServiceDep, solver_presets_creation: SolverPresetsCreation
    ) -> SolverPresets:
        logger.info("Creating new solver presets")
        return service.create_solver_presets(solver_presets_creation)

    @bp.get(
        "/solver-presets/{solver_presets_id}",
        summary="Retrieve solver presets by ID",
    )
    def get_solver_presets(service: LauncherServiceDep, solver_presets_id: SanitizedStr) -> SolverPresets:
        logger.info(f"Retrieving solver presets for ID {solver_presets_id}")
        return service.get_solver_presets(solver_presets_id)

    @bp.get(
        "/solver-presets",
        summary="Retrieve all solver presets",
    )
    def get_solver_presets_list(service: LauncherServiceDep) -> list[SolverPresets]:
        logger.info("Retrieving solver presets")
        return service.get_solver_presets_list()

    @bp.put(
        "/solver-presets/{solver_presets_id}",
        summary="Update an existing solver preset",
    )
    def update_solver_presets(
        service: LauncherServiceDep,
        solver_presets_id: SanitizedStr,
        solver_presets_update: SolverPresetsUpdate,
    ) -> SolverPresets:
        logger.info(f"Updating solver preset for ID {solver_presets_id}")
        return service.update_solver_presets(solver_presets_id, solver_presets_update)

    @bp.delete(
        "/solver-presets/{solver_presets_id}",
        summary="Delete a solver preset",
    )
    def delete_solver_presets(service: LauncherServiceDep, solver_presets_id: SanitizedStr) -> None:
        logger.info(f"Deleting solver preset for ID {solver_presets_id}")
        service.delete_solver_presets(solver_presets_id)

    @bp.get(
        "/launchers/{launcher_id}/config",
        summary="Get the runtime configuration of a launcher",
    )
    def get_launcher_config(service: LauncherServiceDep, launcher_id: SanitizedStr) -> LauncherRuntimeConfig:
        logger.info(f"Fetching runtime configuration for launcher '{launcher_id}'")
        return service.get_runtime_config(launcher_id)

    @bp.put(
        "/launchers/{launcher_id}/config",
        summary="Replace the runtime configuration of a launcher (admin only)",
    )
    def update_launcher_config(
        service: LauncherServiceDep,
        launcher_id: SanitizedStr,
        config: LauncherRuntimeConfig,
    ) -> LauncherRuntimeConfig:
        logger.info(f"Updating runtime configuration for launcher '{launcher_id}'")
        return service.update_runtime_config(launcher_id, config)

    return bp

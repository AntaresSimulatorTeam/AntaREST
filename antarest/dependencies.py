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

"""
This module defines dependencies for all routes of the application.

Design notes:

for now, the definition of dependencies is centralized in that unique file,
and imported in modules that need them.

It would be cleaner to separate **declaration** of dependencies in modules,
from their **provision** at the app level here, to avoid having this kind of circular import
"module -> depend on app for dependencies -> depend on module services".

That would require to use a real DI container such as dishka or lagom, to name
a few --> left for future work.
"""

from collections.abc import AsyncGenerator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, TypeAlias, cast

from fastapi import BackgroundTasks, Depends
from starlette.requests import HTTPConnection, Request
from starlette.responses import Response
from starlette.websockets import WebSocket

from antarest.core.config import Config
from antarest.core.filetransfer.service import FileTransferManager
from antarest.core.jwt import DEFAULT_ADMIN_USER, JWTUser
from antarest.core.maintenance.service import MaintenanceService
from antarest.core.serde.json import from_json
from antarest.core.tasks.service import ITaskService
from antarest.core.utils.fastapi_sqlalchemy import db
from antarest.eventbus.connections import ConnectionManager
from antarest.fastapi_jwt_auth import AuthJWT
from antarest.favorite.service import (
    FavoriteAggregateService,
    FavoriteDirectoryService,
    FavoriteExternalDirectoryService,
    FavoriteStudyService,
)
from antarest.launcher.load_service import LoadService
from antarest.launcher.service import LauncherService
from antarest.login.auth import JwtSettings
from antarest.login.service import LoginService
from antarest.login.utils import current_user_context
from antarest.matrixstore.service import MatrixService
from antarest.output.service import OutputService
from antarest.service_creator import Services
from antarest.study.archive_service import StudyArchiveService
from antarest.study.directory_service import DirectoryService
from antarest.study.service import StudyService
from antarest.study.storage.explorer_service import Explorer
from antarest.study.storage.rawstudy.watcher import Watcher
from antarest.tablemode.service import TableModeService


@dataclass(frozen=True)
class AppState:
    """
    That class centralizes services and config of the application, aimed at being stored in app.state
    """

    config: Config
    services: Services
    ws_manager: ConnectionManager


def get_app_state(request: HTTPConnection) -> AppState:
    return cast(AppState, request.app.state.app_state)


def get_config(request: HTTPConnection) -> Config:
    return get_app_state(request).config


def get_study_service(request: Request) -> StudyService:
    return get_app_state(request).services.study


def get_directory_service(request: Request) -> DirectoryService:
    return get_app_state(request).services.directory


def get_study_archive_service(request: Request) -> StudyArchiveService:
    return get_app_state(request).services.study_archive


def get_explorer(request: Request) -> Explorer:
    return get_app_state(request).services.explorer


def get_watcher(request: Request) -> Watcher:
    return get_app_state(request).services.watcher


def get_login_service(request: HTTPConnection) -> LoginService:
    return get_app_state(request).services.user


def get_launcher_service(request: Request) -> LauncherService:
    launcher = get_app_state(request).services.launcher
    if launcher is None:
        raise ValueError("Launcher service is not configured.")
    return launcher


def get_load_service(request: Request) -> LoadService:
    return get_app_state(request).services.load_service


def get_matrix_service(request: Request) -> MatrixService:
    return get_app_state(request).services.matrix


def get_file_transfer_manager(request: Request) -> FileTransferManager:
    return get_app_state(request).services.file_transfer_manager


def get_output_service(request: Request) -> OutputService:
    return get_app_state(request).services.output_service


def get_favorite_study_service(request: Request) -> FavoriteStudyService:
    return get_app_state(request).services.favorite_study


def get_favorite_directory_service(request: Request) -> FavoriteDirectoryService:
    return get_app_state(request).services.favorite_directory


def get_favorite_external_directory_service(request: Request) -> FavoriteExternalDirectoryService:
    return get_app_state(request).services.favorite_external_directory


def get_favorite_aggregate_service(request: Request) -> FavoriteAggregateService:
    return get_app_state(request).services.favorite_aggregate_service


def get_tablemode_service(request: Request) -> TableModeService:
    return get_app_state(request).services.tablemode_service


def get_task_service(request: Request) -> ITaskService:
    return get_app_state(request).services.task_service


def get_maintenance_service(request: Request) -> MaintenanceService:
    return get_app_state(request).services.maintenance


def get_tmp_export_file(request: Request, background_tasks: BackgroundTasks) -> Path:
    ftm = get_app_state(request).services.file_transfer_manager
    return ftm.request_tmp_file(background_tasks)


def get_auth_service(
    request: HTTPConnection,
    response: Response,
    login_service: LoginService = Depends(get_login_service),
    config: Config = Depends(get_config),
) -> AuthJWT:
    """
    Returns an AuthJWT instance which can be used for authenticating the request.

    Depends on config (in particular for disabling auth), and on login service to check for revoked tokens.
    """

    # TODO: that config part would better be done not on every request, not a blocker though
    if not config.security.disabled:

        @AuthJWT.load_config  # type: ignore
        def get_config() -> JwtSettings:
            return JwtSettings(
                authjwt_secret_key=config.security.jwt_key,
                authjwt_token_location=("headers", "cookies"),
                authjwt_cookie_csrf_protect=False,
            )

        # Set deny list (tokens which do not exist anymore in our DB)

        @AuthJWT.token_in_denylist_loader  # type: ignore
        def check_if_token_is_revoked(decrypted_token: Any) -> bool:
            subject = from_json(decrypted_token["sub"])
            user_id = subject["id"]
            token_type = subject["type"]
            with db():
                return token_type == "bots" and not login_service.exists_bot(user_id)

    match request:
        case Request():
            return AuthJWT(request, response)
        case WebSocket():
            return AuthJWT()
        case _:
            raise ValueError(f"Unsupported request type: {type(request)}")


def get_ws_manager(request: HTTPConnection) -> ConnectionManager:
    return get_app_state(request).ws_manager


# Type aliases to be used for injection in endpoints

AuthDep: TypeAlias = Annotated[AuthJWT, Depends(get_auth_service)]
ConfigDep: TypeAlias = Annotated[Config, Depends(get_config)]
StudyServiceDep: TypeAlias = Annotated[StudyService, Depends(get_study_service)]
DirectoryServiceDep: TypeAlias = Annotated[DirectoryService, Depends(get_directory_service)]
StudyArchiveServiceDep: TypeAlias = Annotated[StudyArchiveService, Depends(get_study_archive_service)]
ExplorerDep: TypeAlias = Annotated[Explorer, Depends(get_explorer)]
WatcherDep: TypeAlias = Annotated[Watcher, Depends(get_watcher)]
LoginServiceDep: TypeAlias = Annotated[LoginService, Depends(get_login_service)]
LauncherServiceDep: TypeAlias = Annotated[LauncherService, Depends(get_launcher_service)]
LoadServiceDep: TypeAlias = Annotated[LoadService, Depends(get_load_service)]
MatrixServiceDep: TypeAlias = Annotated[MatrixService, Depends(get_matrix_service)]
FileTransferManagerDep: TypeAlias = Annotated[FileTransferManager, Depends(get_file_transfer_manager)]
OutputServiceDep: TypeAlias = Annotated[OutputService, Depends(get_output_service)]
FavoriteStudyServiceDep: TypeAlias = Annotated[FavoriteStudyService, Depends(get_favorite_study_service)]
FavoriteDirectoryServiceDep: TypeAlias = Annotated[FavoriteDirectoryService, Depends(get_favorite_directory_service)]
FavoriteExternalDirectoryServiceDep: TypeAlias = Annotated[
    FavoriteExternalDirectoryService, Depends(get_favorite_external_directory_service)
]
FavoriteAggregateServiceDep: TypeAlias = Annotated[FavoriteAggregateService, Depends(get_favorite_aggregate_service)]
TablemodeServiceDep: TypeAlias = Annotated[TableModeService, Depends(get_tablemode_service)]
TaskServiceDep: TypeAlias = Annotated[ITaskService, Depends(get_task_service)]
MaintenanceServiceDep: TypeAlias = Annotated[MaintenanceService, Depends(get_maintenance_service)]
TmpExportFileDep: TypeAlias = Annotated[Path, Depends(get_tmp_export_file)]
ConnectionManagerDep: TypeAlias = Annotated[ConnectionManager, Depends(get_ws_manager)]


async def auth_required(
    auth_jwt: AuthDep,
    config: ConfigDep,
) -> AsyncGenerator[None, None]:
    """
    A FastAPI dependency to require authentication and set the current user context.

    Implementation note:
        This dependency MUST be async, otherwise it's executed in a thread which will
        generally not be the same as the one of the request.
    """
    if config.security.disabled:
        user = DEFAULT_ADMIN_USER
    else:
        auth_jwt.jwt_required()
        user = JWTUser.model_validate(from_json(auth_jwt.get_jwt_subject()))

    with current_user_context(user):
        yield

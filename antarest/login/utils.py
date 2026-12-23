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

from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from re import escape

from antarest.core.jwt import JWTUser
from antarest.core.requests import MustBeAuthenticatedError, UserHasNotPermissionError

_current_user: ContextVar[JWTUser | None] = ContextVar("_current_user", default=None)


def get_current_user() -> JWTUser | None:
    current_user = _current_user.get()
    return current_user


def require_current_user() -> JWTUser:
    if user := get_current_user():
        return user
    raise MustBeAuthenticatedError()


def require_admin_user() -> JWTUser:
    user = require_current_user()
    if not (user.is_site_admin() or user.is_admin_token()):
        raise UserHasNotPermissionError()
    return user


def get_user_id() -> str:
    user = get_current_user()
    return str(escape(str(user.id))) if user else "Unknown"


def get_user_impersonator() -> int:
    user = require_current_user()
    return user.impersonator


@contextmanager
def current_user_context(token: JWTUser | None) -> Generator[JWTUser | None, None, None]:
    reset_token = _current_user.set(token)
    try:
        yield _current_user.get()
    finally:
        _current_user.reset(reset_token)

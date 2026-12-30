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
Vulture whitelist for dynamic, framework-invoked, or third-party-mutated symbols in `antarest/`.

Keep this file minimal. Only add entries that Vulture cannot statically resolve.
"""

from typing import Any

_: Any = None

# Loaded by dotted string path in logging.config.dictConfig (antarest/core/logging/utils.py)
_.CustomDefaultFormatter
_.ContextFilter

# ECS log record fields set on logging.LogRecord and read dynamically by ecs_logging
_.trace_id
_.worker_id

# Overrides configparser.RawConfigParser._write_section (antarest/core/serde/ini_writer.py)
_._write_section

# Mutates third-party attributes (anyio thread limiter in antarest/main.py, Starlette Response in raw_studies_blueprint.py)
_.total_tokens
_.charset

# Deprecated FastAPI query parameter kept for backwards compatibility with webapp
_.create_missing

# Required positional arguments on SQLAlchemy @listens_for callbacks (antarest/core/metrics.py)
_.dbapi_con
_.connection_proxy
_.transaction

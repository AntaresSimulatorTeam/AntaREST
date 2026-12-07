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
Aggregation of the GEMS views of an output, shaped like the aggregation of legacy outputs.
"""

from datetime import datetime

import polars as pl

from antarest.output.filestudy.gems.common import VIEW_DATE_COL
from antarest.study.business.model.gems.view import GemsTimeGranularity


def time_id_expr(granularity: GemsTimeGranularity, start: datetime | None) -> pl.Expr:
    """
    1-based number of periods from `start`, the first date of the view file. An undated file has a single period.
    """
    if start is None:
        return pl.lit(1, dtype=pl.Int64)
    date = pl.col(VIEW_DATE_COL)
    elapsed = date - pl.lit(start)
    match granularity:
        case GemsTimeGranularity.HOUR:
            periods = elapsed.dt.total_hours()
        case GemsTimeGranularity.DAY:
            periods = elapsed.dt.total_days()
        case GemsTimeGranularity.WEEK:
            periods = elapsed.dt.total_days() // 7
        case GemsTimeGranularity.MONTH:
            periods = (date.dt.year().cast(pl.Int64) - start.year) * 12 + date.dt.month().cast(pl.Int64) - start.month
        case GemsTimeGranularity.YEAR:
            periods = date.dt.year().cast(pl.Int64) - start.year
        case _:
            raise ValueError(f"Unknown time granularity '{granularity}'")
    return (periods + 1).cast(pl.Int64)

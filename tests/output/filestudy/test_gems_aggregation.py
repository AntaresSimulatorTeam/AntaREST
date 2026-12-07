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

from datetime import datetime

import polars as pl

from antarest.output.filestudy.gems.aggregation import time_id_expr
from antarest.output.filestudy.gems.common import VIEW_DATE_COL
from antarest.study.business.model.gems.view import GemsTimeGranularity

HOUR = GemsTimeGranularity.HOUR
DAY = GemsTimeGranularity.DAY
WEEK = GemsTimeGranularity.WEEK
MONTH = GemsTimeGranularity.MONTH
YEAR = GemsTimeGranularity.YEAR


def _time_ids(granularity: GemsTimeGranularity, dates: list[datetime | None]) -> list[int]:
    frame = pl.DataFrame({VIEW_DATE_COL: dates}, schema={VIEW_DATE_COL: pl.Datetime("us")})
    return frame.select(time_id_expr(granularity, dates[0]).alias("t"))["t"].to_list()


def test_time_id_counts_periods_from_the_first_date() -> None:
    assert _time_ids(HOUR, [datetime(2026, 7, 15, 22), datetime(2026, 7, 15, 23), datetime(2026, 7, 16, 1)]) == [
        1,
        2,
        4,
    ]
    assert _time_ids(DAY, [datetime(2026, 12, 30), datetime(2026, 12, 31), datetime(2027, 1, 1)]) == [1, 2, 3]
    assert _time_ids(WEEK, [datetime(2026, 7, 15), datetime(2026, 7, 22), datetime(2026, 8, 5)]) == [1, 2, 4]
    assert _time_ids(MONTH, [datetime(2026, 11, 1), datetime(2026, 12, 1), datetime(2027, 2, 1)]) == [1, 2, 4]
    assert _time_ids(YEAR, [datetime(2026, 1, 1), datetime(2027, 1, 1)]) == [1, 2]


def test_time_id_of_an_undated_file_is_one() -> None:
    assert _time_ids(HOUR, [None]) == [1]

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

import polars as pl

from antarest.output.filestudy.gems.common import breakdown_label, parse_breakdown, sort_view_columns


def test_parse_breakdown() -> None:
    assert parse_breakdown("{}") == []
    assert parse_breakdown("{(technology,nuclear)}") == [("technology", "nuclear")]
    assert parse_breakdown("{(name,gas),(company,A)}") == [("name", "gas"), ("company", "A")]
    assert parse_breakdown("{(technology,battery (li-ion))}") == [("technology", "battery (li-ion)")]


def test_breakdown_label() -> None:
    assert breakdown_label("OV_COST", []) == "OV_COST"
    assert breakdown_label("DTG", ["nuclear", "A"]) == "nuclear / A / DTG"


def test_sort_view_columns() -> None:
    columns = pl.DataFrame(
        {
            "metric_id": ["DTG", "OV_COST", "OV_COST", "DTG"],
            "breakdown_properties": ["{(technology,nuclear)}", "{}", "{}", "{(technology,gas)}"],
            "scenario_stat": ["exp", "max", "exp", "exp"],
        }
    )
    assert sort_view_columns(columns).rows() == [
        ("OV_COST", "{}", "exp"),
        ("OV_COST", "{}", "max"),
        ("DTG", "{(technology,gas)}", "exp"),
        ("DTG", "{(technology,nuclear)}", "exp"),
    ]

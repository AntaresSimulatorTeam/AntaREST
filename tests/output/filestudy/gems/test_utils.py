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
import pytest

from antarest.output.filestudy.gems.common import parse_breakdown_properties


def test_parse_breakdown_properties() -> None:
    assert parse_breakdown_properties("{}") == {}
    assert parse_breakdown_properties("") == {}
    assert parse_breakdown_properties("{(name, cluster_X)}") == {"name": "cluster_X"}
    assert parse_breakdown_properties("{(name, cluster_X), (technology, oil)}") == {
        "name": "cluster_X",
        "technology": "oil",
    }
    assert parse_breakdown_properties("{(prop, battery (li-ion))}") == {"prop": "battery (li-ion)"}
    assert parse_breakdown_properties("{(prop, battery (li-ion)), (tech, oil)}") == {
        "prop": "battery (li-ion)",
        "tech": "oil",
    }

    # Error cases
    for invalid_str in [
        "{(prop, battery (li-ion)), tech, oil}",
        "{tech, oil}",
        "(tech, oil)",
        "{(tech oil)}",
    ]:
        with pytest.raises(ValueError, match="Invalid breakdown"):
            parse_breakdown_properties(invalid_str)

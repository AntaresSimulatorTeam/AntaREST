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

from pathlib import Path

import pytest

_OUTPUT_IDS = [
    "20201014-1425eco-goodbye",
    "20201014-1427eco",
    "20241807-1540eco-extra-outputs",
]


@pytest.fixture(params=["in_study", "outside_study"])
def storage_type(request: pytest.FixtureRequest, internal_study_id: str, tmp_path: Path) -> None:
    """Parametrized fixture that runs tests with the outputs stored inside, then outside the study."""
    if request.param == "in_study":
        return

    internal_study_output_dir = tmp_path / "ext_workspace" / "STA-mini" / "output"
    outside_study_output_dir = tmp_path / "all_outputs" / internal_study_id
    outside_study_output_dir.mkdir()
    for output_id in _OUTPUT_IDS:
        internal_study_output_dir.joinpath(output_id).rename(outside_study_output_dir / output_id)

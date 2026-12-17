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

from unittest.mock import Mock, patch

import pytest

from antarest.launcher.ssh_client import SlurmError, calculates_slurm_load

SINFO_OUTPUT = "\n".join(
    ["allocated  80/0/0/80  20.00"]
    + ["mixed#  20/60/0/80  0.00"]
    + ["idle~  0/80/0/80  0.00"] * 2
    + ["idle~  0/4/0/4  0.00"] * 5
)


@patch("antarest.launcher.ssh_client.execute_command", side_effect=[SINFO_OUTPUT, "4"])
def test_calculates_slurm_load_with_powered_down_nodes(_: Mock) -> None:
    allocated_cpu_rate, cluster_load_rate, queued_jobs = calculates_slurm_load(Mock(), "")

    assert allocated_cpu_rate == pytest.approx(100 * 100 / 340)
    assert cluster_load_rate == pytest.approx(100 * 20 / 80)
    assert queued_jobs == 4


@patch("antarest.launcher.ssh_client.execute_command", side_effect=["down*  0/0/24/24  N/A", "0"])
def test_calculates_slurm_load_without_usable_node(_: Mock) -> None:
    assert calculates_slurm_load(Mock(), "") == (0, 0, 0)


def test_calculates_slurm_load_without_private_key_fails() -> None:
    ssh_config = Mock()
    with pytest.raises(SlurmError):
        calculates_slurm_load(ssh_config, "fake_partition")

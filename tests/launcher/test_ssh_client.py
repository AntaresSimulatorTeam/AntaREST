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

from unittest.mock import Mock

import pytest

from antarest.launcher.ssh_client import (
    SlurmError,
    calculates_slurm_load,
    compute_allocated_cpu_rate,
    compute_cluster_load_rate,
    parse_nodes_usage,
)

SINFO_OUTPUT = "\n".join(
    ["allocated  80/0/0/80  20.00"]
    + ["mixed#  20/60/0/80  0.00"]
    + ["idle~  0/80/0/80  0.00"] * 2
    + ["idle~  0/4/0/4  0.00"] * 5
)


def test_slurm_load_with_powered_down_nodes() -> None:
    nodes = parse_nodes_usage(SINFO_OUTPUT)

    assert compute_allocated_cpu_rate(nodes) == pytest.approx(100 * 100 / 340)
    assert compute_cluster_load_rate(nodes) == pytest.approx(100 * 20 / 80)


def test_slurm_load_without_usable_node() -> None:
    nodes = parse_nodes_usage("down*  0/0/24/24  N/A")

    assert compute_allocated_cpu_rate(nodes) == 0
    assert compute_cluster_load_rate(nodes) == 0


def test_calculates_slurm_load_without_private_key_fails() -> None:
    ssh_config = Mock()
    with pytest.raises(SlurmError):
        calculates_slurm_load(ssh_config, "fake_partition")

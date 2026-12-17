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

import contextlib
import shlex
from dataclasses import dataclass
from typing import Any, Iterator

import paramiko

from antarest.launcher.ssh_config import SSHConfigDTO

POWERED_DOWN = "~"
POWERING_UP = "#"
POWERING_DOWN = "%"
NOT_RUNNING_STATE_SUFFIXES = (POWERED_DOWN, POWERING_UP, POWERING_DOWN)


@contextlib.contextmanager
def ssh_client(ssh_config: SSHConfigDTO) -> Iterator[paramiko.SSHClient]:
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        hostname=ssh_config.hostname,
        port=ssh_config.port,
        username=ssh_config.username,
        pkey=paramiko.RSAKey.from_private_key_file(filename=str(ssh_config.private_key_file)),
        timeout=600,
        allow_agent=False,
    )
    with contextlib.closing(client):
        yield client


class SlurmError(Exception):
    pass


def execute_command(ssh_config: SSHConfigDTO, args: list[str]) -> Any:
    command = " ".join(args)
    try:
        with ssh_client(ssh_config) as client:
            _, stdout, stderr = client.exec_command(command, timeout=10)
            output = stdout.read().decode("utf-8").strip()
            error = stderr.read().decode("utf-8").strip()
    except (paramiko.AuthenticationException, paramiko.SSHException, TimeoutError, OSError) as e:
        raise SlurmError(f"Can't retrieve SLURM information: {e}") from e
    if error:
        raise SlurmError(f"Can't retrieve SLURM information: {error}")
    return output


@dataclass(frozen=True)
class NodeUsage:
    state: str
    allocated_cpus: int
    idle_cpus: int
    total_cpus: int
    cpu_load: float | None

    @property
    def is_running(self) -> bool:
        return not self.state.startswith("down") and not self.state.endswith(NOT_RUNNING_STATE_SUFFIXES)


def parse_nodes_usage(sinfo_output: str) -> list[NodeUsage]:
    """
    Parses the output of `sinfo -N -O StateLong,CPUsState,CPUsLoad --noheader`.
    """
    nodes = []
    for line in sinfo_output.splitlines():
        state, cpus_state, cpu_load = line.split()
        allocated, idle, _, total = map(int, cpus_state.split("/"))
        nodes.append(
            NodeUsage(
                state=state,
                allocated_cpus=allocated,
                idle_cpus=idle,
                total_cpus=total,
                cpu_load=None if cpu_load == "N/A" else float(cpu_load),
            )
        )
    return nodes


def compute_allocated_cpu_rate(nodes: list[NodeUsage]) -> float:
    """
    Returns the percentage of allocated CPUs among the usable ones, in range [0, 100].

    Powered down nodes are part of the usable capacity, since SLURM starts them on demand.
    """
    allocated_cpus = sum(node.allocated_cpus for node in nodes)
    usable_cpus = allocated_cpus + sum(node.idle_cpus for node in nodes)
    return 100 * allocated_cpus / max(usable_cpus, 1)


def compute_cluster_load_rate(nodes: list[NodeUsage]) -> float:
    """
    Returns the percentage of CPU load of the running nodes, in range [0, 100].

    SLURM reports a load of 0 for the nodes that are not running, so they are left out.
    """
    cpu_load = 0.0
    running_cpus = 0
    for node in nodes:
        if node.is_running and node.cpu_load is not None:
            cpu_load += node.cpu_load
            running_cpus += node.total_cpus
    return 100 * min(1.0, cpu_load / max(running_cpus, 1))


def calculates_slurm_load(ssh_config: SSHConfigDTO, partition: str) -> tuple[float, float, int]:
    """
    Returns the used/load of the SLURM cluster or local machine in percentage and the number of queued jobs.

    Args:
        ssh_config: SSH configuration to connect to the SLURM server.
        partition: Name of the partition to query, or empty string to query all partitions.

    Returns:
        - percentage of used CPUs in the cluster, in range [0, 100]
        - percentage of CPU load on the running nodes, in range [0, 100]
        - number of queued jobs
    """
    partition_arg = f"--partition={partition}" if partition else ""

    arg_list = ["sinfo", partition_arg, "-N", "-O", "StateLong,CPUsState,CPUsLoad", "--noheader"]
    sinfo_output = execute_command(ssh_config, arg_list)
    if not sinfo_output:
        args = " ".join(map(shlex.quote, arg_list))
        raise SlurmError(f"Can't retrieve SLURM information: [{args}] returned no result")
    nodes = parse_nodes_usage(sinfo_output)

    arg_list = ["squeue", partition_arg, "--noheader", "-t", "pending", "|", "wc", "-l"]
    queued_jobs = execute_command(ssh_config, arg_list)
    if not queued_jobs:
        args = " ".join(map(shlex.quote, arg_list))
        raise SlurmError(f"Can't retrieve SLURM information: [{args}] returned no result")

    return compute_allocated_cpu_rate(nodes), compute_cluster_load_rate(nodes), int(queued_jobs)

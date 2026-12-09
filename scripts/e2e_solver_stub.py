#!/usr/bin/env python3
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

"""Fake Antares solver for Playwright E2E tests, invoked by LocalLauncher as `<binary> [flags...] <export_path>`."""

import shutil
import signal
import sys
import time
from pathlib import Path
from types import FrameType
from typing import Literal

SolverMode = Literal["fast", "slow"]

OUTPUT_NAME = "20260101-1200eco-e2e"
INFO_ANTARES_OUTPUT = """[general]
version = 930
name = e2e
mode = Economy
date = 2026.01.01 - 12:00
title = 2026.01.01 - 12:00
timestamp = 1767268800
"""
PARAMETERS_INI = """[general]
nbyears = 1
year-by-year = false

[output]
synthesis = true

[optimization]
simplex-range = week
"""
SLOW_STEP_S = 0.25
SLOW_TICK_EVERY_STEPS = 2
SLOW_TIMEOUT_S = 30.0


def emit_stdout(message: str) -> None:
    print(f"E2E_SOLVER_STDOUT: {message}", flush=True)


def emit_stderr(message: str) -> None:
    print(f"E2E_SOLVER_STDERR: {message}", file=sys.stderr, flush=True)


def run_fast(export_path: Path) -> int:
    emit_stdout("fast mode started")
    emit_stderr("diagnostic notice")
    output_dir = export_path / "output" / OUTPUT_NAME
    (output_dir / "about-the-study").mkdir(parents=True, exist_ok=True)
    (output_dir / "info.antares-output").write_text(INFO_ANTARES_OUTPUT)
    generaldata = export_path / "settings" / "generaldata.ini"
    params_target = output_dir / "about-the-study" / "parameters.ini"
    if generaldata.is_file():
        shutil.copyfile(generaldata, params_target)
    else:
        params_target.write_text(PARAMETERS_INI)
    (output_dir / "checkIntegrity.txt").touch()
    emit_stdout("simulation completed")
    return 0


def run_slow() -> int:
    stopped = False

    def on_sigterm(_signum: int, _frame: FrameType | None) -> None:
        nonlocal stopped
        stopped = True

    signal.signal(signal.SIGTERM, on_sigterm)
    emit_stdout("slow mode started")
    emit_stderr("slow mode diagnostic")
    deadline = time.monotonic() + SLOW_TIMEOUT_S
    step = 0
    while time.monotonic() < deadline:
        time.sleep(SLOW_STEP_S)
        if stopped:
            emit_stdout("received SIGTERM")
            return 143
        step += 1
        if step % SLOW_TICK_EVERY_STEPS == 0:
            emit_stdout(f"tick {step // SLOW_TICK_EVERY_STEPS}")
    return 1


def main() -> int:
    flags, export_path = sys.argv[1:-1], Path(sys.argv[-1])
    mode: SolverMode = "slow" if "--solver-logs" in flags else "fast"
    return run_slow() if mode == "slow" else run_fast(export_path)


if __name__ == "__main__":
    sys.exit(main())

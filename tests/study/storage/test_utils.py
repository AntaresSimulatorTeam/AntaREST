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
import sys
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

import pytest

from antarest.core.utils.utils import MAX_PATH_DEPTH, has_safe_parts, is_path_safe
from antarest.study.storage.utils import find_single_output_path


def test_is_path_safe_within_workspace(tmp_path: Path) -> None:
    # Test case: folder within the workspace
    folder = "project"
    assert is_path_safe(tmp_path, folder) is True


def test_is_path_safe_outside_workspace(tmp_path: Path) -> None:
    # Test case: folder outside the workspace
    folder = "../outside"
    assert is_path_safe(tmp_path, folder) is False


def test_is_path_safe_home_directory(tmp_path: Path) -> None:
    # Test case: folder outside the workspace
    folder = "/~/project"
    assert is_path_safe(tmp_path, folder) is False


def test_is_path_safe_traversal_attack(tmp_path: Path) -> None:
    # Test case: folder with traversal attack attempt
    folder = "../../etc/passwd"
    assert is_path_safe(tmp_path, folder) is False


def test_is_path_safe_nested_folder(tmp_path: Path) -> None:
    # Test case: nested folder within the workspace
    folder = "project/subfolder"
    assert is_path_safe(tmp_path, folder) is True


def test_is_path_safe_rejects_parent_component_within_workspace(tmp_path: Path) -> None:
    # ".." is rejected even when the path would land back inside the workspace
    assert is_path_safe(tmp_path, "project/../other") is False


@pytest.mark.parametrize(("depth", "expected"), [(MAX_PATH_DEPTH, True), (MAX_PATH_DEPTH + 1, False)])
def test_is_path_safe_depth_limit(tmp_path: Path, depth: int, expected: bool) -> None:
    assert is_path_safe(tmp_path, "/".join(["a"] * depth)) is expected


@pytest.mark.skipif(sys.platform == "win32", reason="Relies on symlinks")
def test_is_path_safe_rejects_symlink_loop(tmp_path: Path) -> None:
    (tmp_path / "loop").symlink_to("loop")
    assert is_path_safe(tmp_path, "loop/child") is False


def test_is_path_safe_rejects_absolute_path_inside_parent(tmp_path: Path) -> None:
    (tmp_path / "project").mkdir()
    assert is_path_safe(tmp_path, str(tmp_path / "project")) is False


@pytest.mark.parametrize(
    ("sub_path", "expected"),
    [
        ("dir/sub dir", True),
        # Absolute: a drive, a drive-relative path, a UNC share or a root
        ("C:/Users/runner/workspace/dir", False),
        ("D:secret", False),
        ("//server/share/dir", False),
        ("/dir", False),
        # A colon in a component names an NTFS stream
        ("dir/D:x", False),
        ("dir/notes.txt:hidden", False),
        ("dir/folder::$INDEX_ALLOCATION", False),
    ],
)
def test_has_safe_parts_on_windows(sub_path: str, expected: bool) -> None:
    # Only Windows path parsing is simulated: a colon is a valid file name character on POSIX
    with patch("antarest.core.utils.utils.Path", PureWindowsPath):
        assert has_safe_parts(sub_path) is expected


def test_is_path_safe_allows_missing_path(tmp_path: Path) -> None:
    # A missing path is not unsafe: callers report it as not found
    assert is_path_safe(tmp_path, "missing/child") is True


def test_find_single_output_path_normal(tmp_path: Path) -> None:
    output_dir = tmp_path / "output"
    sim_dir = output_dir / "20241201-1200eco"
    sim_dir.mkdir(parents=True)
    (sim_dir / "info.antares-output").touch()
    (sim_dir / "economy").mkdir()  # multiple children → no recursion
    assert find_single_output_path(output_dir) == sim_dir


def test_find_single_output_path_zip(tmp_path: Path) -> None:
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    zip_file = output_dir / "result.zip"
    zip_file.touch()
    assert find_single_output_path(output_dir) == zip_file


def test_find_single_output_path_failed_launch_returns_file(tmp_path: Path) -> None:
    # A failed launch leaves only simulation.log; must return the file, not crash.
    output_dir = tmp_path / "output"
    sim_dir = output_dir / "20241201-1200eco"
    sim_dir.mkdir(parents=True)
    log_file = sim_dir / "simulation.log"
    log_file.write_text("solver crashed")
    assert find_single_output_path(output_dir) == log_file

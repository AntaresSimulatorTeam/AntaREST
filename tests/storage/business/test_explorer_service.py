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

import os
import sys
from pathlib import Path, PurePosixPath, PureWindowsPath
from unittest.mock import patch

import pytest

from antarest.core.config import Config, StorageConfig, WorkspaceConfig
from antarest.core.exceptions import FolderNotFoundInWorkspace
from antarest.core.utils.utils import MAX_PATH_DEPTH
from antarest.study.model import DEFAULT_WORKSPACE_NAME, FolderDTO, WorkspaceDTO
from antarest.study.storage.explorer_service import Explorer
from antarest.study.storage.utils import is_workspace_path_safe, rec_scan_for_studies


def build_config(root: Path) -> Config:
    return Config(
        storage=StorageConfig(
            workspaces={
                DEFAULT_WORKSPACE_NAME: WorkspaceConfig(path=root / DEFAULT_WORKSPACE_NAME),
                "diese": WorkspaceConfig(path=root / "diese", filter_out=[".git", ".*RECYCLE.BIN"]),
                "test": WorkspaceConfig(path=root / "test"),
            }
        ),
    )


def build_config_windows(root: Path) -> Config:
    drive = f"{os.path.splitdrive(str(root))[0]}\\"
    return Config(
        storage=StorageConfig(
            workspaces={
                DEFAULT_WORKSPACE_NAME: WorkspaceConfig(path=root / DEFAULT_WORKSPACE_NAME),
                drive: WorkspaceConfig(path=root),
            }
        ),
    )


def link_directory(link: Path, target: Path) -> None:
    """Create a directory link. Windows uses a junction, which needs no symlink privilege."""
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


@pytest.fixture
def config_scenario_a(tmp_path: Path) -> Config:
    default = tmp_path / "default"
    default.mkdir()
    a = default / "studyA"
    a.mkdir()
    (a / "study.antares").touch()

    diese = tmp_path / "diese"
    diese.mkdir()
    c = diese / "folder/studyC"
    c.mkdir(parents=True)
    (c / "study.antares").touch()

    d = diese / "folder/subfolder1"
    d.mkdir(parents=True)
    (d / "trash").touch()

    d = diese / "folder/subfolder2"
    d.mkdir(parents=True)
    (d / "trash").touch()

    d = diese / "folder/subfolder3"
    d.mkdir(parents=True)
    (d / "trash").touch()

    e = diese / "folder/study_folder"
    e.mkdir(parents=True)
    (e / "study.antares").touch()

    f = diese / "folder/another_folder"
    f.mkdir(parents=True)
    (f / "AW_NO_SCAN").touch()
    (f / "study.antares").touch()

    d = diese / ".git"
    d.mkdir(parents=True)
    (d / "config.txt").touch()

    d = diese / ".hidden_folder"
    d.mkdir(parents=True)
    (d / "config.txt").touch()

    d = diese / "$RECYCLE.BIN"
    d.mkdir(parents=True)
    (d / "trash").touch()

    config = build_config(tmp_path)
    return config


def test_list_dir_link_to_another_workspace(tmp_path: Path) -> None:
    config = build_config(tmp_path)
    source = config.storage.workspaces["diese"].path
    target = config.storage.workspaces["test"].path
    internal = config.storage.workspaces[DEFAULT_WORKSPACE_NAME].path
    unconfigured = tmp_path / "unconfigured"
    source.mkdir()
    (target / "nested").mkdir(parents=True)
    internal.mkdir()
    (internal / "study.antares").touch()
    unconfigured.mkdir()
    link_directory(source / "linked", target)
    link_directory(source / "internal", internal)
    link_directory(source / "unconfigured", unconfigured)
    link_directory(internal / "back-out", target / "nested")

    with pytest.raises(FolderNotFoundInWorkspace):
        Explorer(config).list_dir("diese", "linked")

    explorer = Explorer(config.model_copy(update={"desktop_mode": True}))
    source_folders = {folder.name: folder for folder in explorer.list_dir("diese", "")}
    assert source_folders["internal"].is_study_folder
    assert [folder.name for folder in explorer.list_dir("diese", "internal")] == ["back-out"]
    assert explorer.list_dir("diese", "internal/back-out") == []
    studies = rec_scan_for_studies(source, "diese", [], [".*"], [], max_depth=1)
    assert [(study.workspace, study.path) for study in studies] == [("diese", source / "internal")]
    folders = explorer.list_dir("diese", "linked")
    assert [(folder.workspace, folder.path) for folder in folders] == [("diese", PurePosixPath("linked/nested"))]

    # "../test" would land in a configured workspace, but ".." is rejected before resolving
    # str(target) is absolute: it lands in the configured "test" workspace but is outside "diese"
    for path in ("unconfigured", "../test", str(unconfigured), str(target)):
        with pytest.raises(FolderNotFoundInWorkspace) as error:
            explorer.list_dir("diese", path)
        assert error.value.detail == f"Invalid path for folder: {path!r}"


@pytest.mark.parametrize(
    ("folder", "expected"),
    [
        ("/".join(["a"] * MAX_PATH_DEPTH), True),
        ("/".join(["a"] * (MAX_PATH_DEPTH + 1)), False),
        # Lands back in the existing folder "a", but ".." is rejected anyway
        ("a/../a", False),
    ],
)
def test_desktop_workspace_validation_checks_path_parts(tmp_path: Path, folder: str, expected: bool) -> None:
    config = build_config(tmp_path).model_copy(update={"desktop_mode": True})
    workspace = config.storage.workspaces["diese"]
    (workspace.path / "a").mkdir(parents=True)
    assert is_workspace_path_safe(config, workspace, folder) is expected


def test_workspace_validation_allows_a_missing_folder_reported_as_not_found(tmp_path: Path) -> None:
    config = build_config(tmp_path).model_copy(update={"desktop_mode": True})
    workspace = config.storage.workspaces["diese"]
    workspace.path.mkdir()
    assert is_workspace_path_safe(config, workspace, "missing/child")
    with pytest.raises(FolderNotFoundInWorkspace) as error:
        Explorer(config).list_dir("diese", "missing/child")
    assert error.value.detail == "Path is not a directory: 'missing/child'"


@pytest.mark.skipif(sys.platform == "win32", reason="Relies on symlinks")
def test_desktop_workspace_validation_rejects_symlink_loop(tmp_path: Path) -> None:
    config = build_config(tmp_path).model_copy(update={"desktop_mode": True})
    workspace = config.storage.workspaces["diese"]
    workspace.path.mkdir()
    (workspace.path / "loop").symlink_to("loop")

    with pytest.raises(FolderNotFoundInWorkspace) as error:
        Explorer(config).list_dir("diese", "loop/child")
    assert error.value.detail == "Invalid path for folder: 'loop/child'"


@pytest.mark.parametrize("folder", ["dir/C:foo", "dir/c:", "dir/D:x", "dir/managed::$INDEX_ALLOCATION"])
def test_desktop_workspace_validation_rejects_windows_drive_or_stream_components(tmp_path: Path, folder: str) -> None:
    config = build_config(tmp_path).model_copy(update={"desktop_mode": True})
    # Only Windows path parsing is simulated: a colon is a valid file name character on POSIX
    with patch("antarest.core.utils.utils.Path", PureWindowsPath):
        assert not is_workspace_path_safe(config, config.storage.workspaces["diese"], folder)


def test_list_dir_empty_string(config_scenario_a: Config) -> None:
    explorer = Explorer(config_scenario_a)
    result = explorer.list_dir("diese", "")

    # We don't want to see the .git folder or the $RECYCLE.BIN as they were ignored in the workspace config
    assert len(result) == 1
    assert result[0] == FolderDTO(path=Path("folder"), workspace="diese", name="folder", has_children=True)


def test_list_dir_show_hidden_file(config_scenario_a: Config) -> None:
    explorer = Explorer(config_scenario_a)
    result = explorer.list_dir("diese", "", show_hidden_file=True)

    # explicit ask to show hidden files
    assert len(result) == 2
    assert (
        FolderDTO(path=Path(".hidden_folder"), workspace="diese", name=".hidden_folder", has_children=False) in result
    )
    assert FolderDTO(path=Path("folder"), workspace="diese", name="folder", has_children=True) in result


def test_list_dir_several_subfolders(config_scenario_a: Config) -> None:
    explorer = Explorer(config_scenario_a)
    result = explorer.list_dir("diese", "folder")

    assert len(result) == 5
    folder_path = Path("folder")
    assert (
        FolderDTO(path=(folder_path / "subfolder1"), workspace="diese", name="subfolder1", has_children=False) in result
    )
    assert (
        FolderDTO(path=(folder_path / "subfolder2"), workspace="diese", name="subfolder2", has_children=False) in result
    )
    assert (
        FolderDTO(path=(folder_path / "subfolder3"), workspace="diese", name="subfolder3", has_children=False) in result
    )
    assert (
        FolderDTO(
            path=(folder_path / "study_folder"),
            workspace="diese",
            name="study_folder",
            has_children=False,
            is_study_folder=True,
        )
        in result
    )
    assert (
        FolderDTO(
            path=(folder_path / "studyC"), workspace="diese", name="studyC", has_children=False, is_study_folder=True
        )
        in result
    )

    assert str(result[0].path) == result[0].path.as_posix()
    parent_path = result[0].model_dump()["parent_path"]
    assert isinstance(parent_path, PurePosixPath)
    assert str(parent_path) == parent_path.as_posix()


def test_list_dir_in_empty_folder(config_scenario_a: Config) -> None:
    explorer = Explorer(config_scenario_a)
    result = explorer.list_dir("diese", "folder/subfolder1")

    assert len(result) == 0


def test_list_dir_with_permission_error(config_scenario_a: Config) -> None:
    explorer = Explorer(config_scenario_a)
    with patch.object(Path, "iterdir", side_effect=PermissionError("Permission denied")):
        # asserts the endpoint doesn't fail but rather returns an empty list
        result = explorer.list_dir("diese", "folder")
        assert len(result) == 0


def test_list_workspaces(tmp_path: Path) -> None:
    config = build_config(tmp_path)
    explorer = Explorer(config)

    result = explorer.list_workspaces()
    expected = [
        WorkspaceDTO(
            name="diese",
        ),
        WorkspaceDTO(
            name="test",
        ),
    ]

    assert result == expected

    if sys.platform == "win32":
        config = build_config_windows(tmp_path)
        explorer = Explorer(config)

        result = explorer.list_workspaces()
        assert len(result) == 1
        assert result[0].disk_name is not None

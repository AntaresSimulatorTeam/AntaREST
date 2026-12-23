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

import random
import textwrap
import uuid
from argparse import Namespace
from pathlib import Path
from typing import Any
from unittest.mock import ANY, Mock, patch

import pytest
from antares.study.version import SolverMinorVersion, SolverVersion
from antareslauncher.data_repo.data_repo_tinydb import DataRepoTinydb
from antareslauncher.enums import XpansionMode
from antareslauncher.main import MainParameters
from antareslauncher.study_dto import StudyDTO

from antarest.core.config import (
    NbCoresConfig,
    SlurmConfig,
    TimeLimitConfig,
)
from antarest.core.jwt import JWTUser
from antarest.launcher.adapters.abstractlauncher import SimulationLogs
from antarest.launcher.adapters.slurm_launcher.slurm_launcher import (
    LOG_DIR_NAME,
    SlurmLauncher,
    VersionNotSupportedError,
)
from antarest.launcher.model import (
    JobStatus,
    LauncherParametersDTO,
    LauncherRuntimeConfig,
    SlurmRuntimeConfig,
    XpansionParametersDTO,
)


@pytest.fixture
def launcher_config(tmp_path: Path) -> SlurmConfig:
    data = {
        "id": "slurm_id",
        "type": "slurm",
        "name": "slurm",
        "local_workspace": tmp_path,
        "username": "john",
        "hostname": "slurm-001",
        "port": 22,
        "private_key_file": Path("/home/john/.ssh/id_rsa"),
        "key_password": "password",
        "password": "password",
        "default_wait_time": 10,
        "default_time_limit": 24 * 3600,  # 24 hours
        "default_json_db_name": "antares.db",
        "slurm_script_path": "/path/to/slurm/launcher.sh",
        "partition": "fake_partition",
        "max_cores": 32,
        "antares_versions_on_remote_server": ["840", "850", "860"],
        "enable_nb_cores_detection": False,
        "nb_cores": {"min": 1, "default": 34, "max": 36},
    }
    return SlurmConfig.model_validate(data)


def test_init_slurm_launcher_arguments(tmp_path: Path) -> None:
    config = SlurmConfig(
        id="slurm_id",
        name="slurm",
        default_wait_time=42,
        time_limit=TimeLimitConfig(),
        nb_cores=NbCoresConfig(min=1, default=30, max=36),
        local_workspace=tmp_path,
    )

    slurm_launcher = SlurmLauncher(
        config=config, callbacks=Mock(), event_bus=Mock(), cache=Mock(), use_private_workspace=False
    )

    arguments = slurm_launcher._init_launcher_arguments()

    assert not arguments.wait_mode
    assert not arguments.check_queue
    assert not arguments.wait_mode
    assert not arguments.check_queue
    assert arguments.json_ssh_config is None
    assert arguments.job_id_to_kill is None
    assert not arguments.xpansion_mode
    assert not arguments.version
    assert not arguments.post_processing

    assert config is not None
    assert Path(arguments.studies_in) == config.local_workspace / "STUDIES_IN"
    assert Path(arguments.output_dir) == config.local_workspace / "OUTPUT"
    assert Path(arguments.log_dir) == config.local_workspace / "LOGS"


def test_init_slurm_launcher_arguments_multi_worker(tmp_path: Path) -> None:
    config = SlurmConfig(
        id="slurm_id",
        name="slurm",
        default_wait_time=42,
        time_limit=TimeLimitConfig(),
        nb_cores=NbCoresConfig(min=1, default=30, max=36),
        local_workspace=tmp_path,
    )

    slurm_launcher = SlurmLauncher(
        config=config, callbacks=Mock(), event_bus=Mock(), cache=Mock(), workspace_id="workspace-5"
    )

    arguments = slurm_launcher._init_launcher_arguments()

    assert not arguments.wait_mode
    assert not arguments.check_queue
    assert not arguments.wait_mode
    assert not arguments.check_queue
    assert arguments.json_ssh_config is None
    assert arguments.job_id_to_kill is None
    assert not arguments.xpansion_mode
    assert not arguments.version
    assert not arguments.post_processing

    assert config is not None
    assert Path(arguments.studies_in) == config.local_workspace / "workspace-5" / "STUDIES_IN"
    assert Path(arguments.output_dir) == config.local_workspace / "workspace-5" / "OUTPUT"
    assert Path(arguments.log_dir) == config.local_workspace / "LOGS"  # Log dir is shared between workers


def test_init_slurm_launcher_parameters(tmp_path: Path) -> None:
    config = SlurmConfig(
        id="slurm_id",
        name="slurm",
        local_workspace=tmp_path,
        default_json_db_name="default_json_db_name",
        slurm_script_path="slurm_script_path",
        partition="fake_partition",
        antares_versions_on_remote_server=[SolverVersion.parse(840), SolverVersion.parse("10.2")],
        username="username",
        hostname="hostname",
        port=42,
        private_key_file=Path("private_key_file"),
        key_password="key_password",
        password="password",
    )

    slurm_launcher = SlurmLauncher(
        config=config, callbacks=Mock(), event_bus=Mock(), cache=Mock(), use_private_workspace=False
    )

    main_parameters = slurm_launcher._init_launcher_parameters()
    assert config is not None
    assert main_parameters.json_dir == config.local_workspace
    assert main_parameters.default_json_db_name == config.default_json_db_name
    assert main_parameters.slurm_script_path == config.slurm_script_path
    assert main_parameters.partition == config.partition
    assert main_parameters.antares_versions_on_remote_server == config.antares_versions_on_remote_server
    assert main_parameters.default_ssh_dict == {
        "username": config.username,
        "hostname": config.hostname,
        "port": config.port,
        "private_key_file": config.private_key_file,
        "key_password": config.key_password,
        "password": config.password,
    }
    assert main_parameters.db_primary_key == "name"


def test_init_slurm_launcher_parameters_multi_worker(tmp_path: Path) -> None:
    config = SlurmConfig(
        id="slurm_id",
        name="slurm",
        local_workspace=tmp_path,
        default_json_db_name="default_json_db_name",
        slurm_script_path="slurm_script_path",
        partition="fake_partition",
        antares_versions_on_remote_server=[SolverVersion.parse(840), SolverVersion.parse("10.2")],
        username="username",
        hostname="hostname",
        port=42,
        private_key_file=Path("private_key_file"),
        key_password="key_password",
        password="password",
    )

    slurm_launcher = SlurmLauncher(
        config=config, callbacks=Mock(), event_bus=Mock(), cache=Mock(), workspace_id="workspace-5"
    )

    main_parameters = slurm_launcher._init_launcher_parameters()
    assert config is not None
    assert main_parameters.json_dir == config.local_workspace / "workspace-5"
    assert main_parameters.default_json_db_name == config.default_json_db_name
    assert main_parameters.slurm_script_path == config.slurm_script_path
    assert main_parameters.partition == config.partition
    assert main_parameters.antares_versions_on_remote_server == config.antares_versions_on_remote_server
    assert main_parameters.default_ssh_dict == {
        "username": config.username,
        "hostname": config.hostname,
        "port": config.port,
        "private_key_file": config.private_key_file,
        "key_password": config.key_password,
        "password": config.password,
    }
    assert main_parameters.db_primary_key == "name"


def test_slurm_launcher_delete_function(tmp_path: str) -> None:
    config = SlurmConfig(id="slurm_id", name="slurm", local_workspace=Path(tmp_path))
    slurm_launcher = SlurmLauncher(
        config=config,
        callbacks=Mock(),
        event_bus=Mock(),
        use_private_workspace=False,
        cache=Mock(),
    )
    directory_path = Path(tmp_path) / "directory"
    directory_path.mkdir()
    (directory_path / "file.txt").touch()

    file_path = Path(tmp_path) / "some.log"
    file_path.touch()
    assert file_path.exists()

    slurm_launcher._delete_workspace_file(directory_path)
    slurm_launcher._delete_workspace_file(file_path)

    assert not directory_path.exists()
    assert not file_path.exists()


def test_extra_parameters(launcher_config: SlurmConfig) -> None:
    """
    The goal of this unit test is to control the protected method `_check_and_apply_launcher_params`,
    which is called by the `SlurmLauncher.run_study` function, in a separate thread.

    The `_check_and_apply_launcher_params` method extract the parameters from the configuration
    and populate a `argparse.Namespace` which is used to launch a simulation using Antares Launcher.

    We want to make sure all the parameters are populated correctly.
    """
    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        cache=Mock(),
    )

    apply_params = slurm_launcher._apply_params
    launcher_params = apply_params(LauncherParametersDTO())
    assert launcher_config is not None
    assert launcher_params.n_cpu == launcher_config.nb_cores.default
    assert launcher_params.time_limit == launcher_config.time_limit.default * 3600
    assert not launcher_params.xpansion_mode
    assert not launcher_params.post_processing

    for other_opts in ["", 'xpress param-optim1="THREADS 4 PRESOLVE 1"']:
        # Ensures `other_options` field is not modified
        launcher_params = apply_params(LauncherParametersDTO(other_options=other_opts))
        assert launcher_params.other_options == other_opts

    for other_opts in ["'single_quote_opt'", "xpress param-optim1='THREADS 4 PRESOLVE 1'"]:
        # Ensures we don't authorize single quotes inside the `other_options` field
        with pytest.raises(
            ValueError, match="Other options cannot contain a single quote, you should use double quotes instead"
        ):
            apply_params(LauncherParametersDTO(other_options=other_opts))

    launcher_params = apply_params(LauncherParametersDTO(nb_cpu=12))
    assert launcher_params.n_cpu == 12

    launcher_params = apply_params(LauncherParametersDTO(nb_cpu=999))
    assert launcher_params.n_cpu == launcher_config.nb_cores.default  # out of range

    # Bypass validation to exercise the fallback for a malformed DTO.
    _config_time_limit = launcher_config.time_limit
    none_time_limit: Any = None
    launcher_params = apply_params(LauncherParametersDTO.model_construct(time_limit=none_time_limit))
    assert launcher_params.time_limit == _config_time_limit.default * 3600

    launcher_params = apply_params(LauncherParametersDTO(time_limit=10))  # 10 seconds
    assert launcher_params.time_limit == _config_time_limit.min * 3600

    launcher_params = apply_params(LauncherParametersDTO(time_limit=999999999))
    assert launcher_params.time_limit == _config_time_limit.max * 3600

    _time_limit_sec = random.randrange(_config_time_limit.min, _config_time_limit.max) * 3600
    launcher_params = apply_params(LauncherParametersDTO(time_limit=_time_limit_sec))
    assert launcher_params.time_limit == _time_limit_sec

    launcher_params = apply_params(LauncherParametersDTO(xpansion=False))
    assert launcher_params.xpansion_mode is None
    assert launcher_params.other_options == ""

    launcher_params = apply_params(LauncherParametersDTO(xpansion=True))
    assert launcher_params.xpansion_mode == "cpp"
    assert launcher_params.other_options == ""

    launcher_params = apply_params(LauncherParametersDTO(xpansion=True, xpansion_r_version=True))
    assert launcher_params.xpansion_mode == "r"
    assert launcher_params.other_options == ""

    launcher_params = apply_params(LauncherParametersDTO(xpansion=XpansionParametersDTO(sensitivity_mode=False)))
    assert launcher_params.xpansion_mode == "cpp"
    assert launcher_params.other_options == ""

    launcher_params = apply_params(LauncherParametersDTO(xpansion=XpansionParametersDTO(sensitivity_mode=True)))
    assert launcher_params.xpansion_mode == "cpp"
    assert launcher_params.other_options == "xpansion_sensitivity"

    launcher_params = apply_params(LauncherParametersDTO(xpansion=XpansionParametersDTO(adequacy_criterion=False)))
    assert launcher_params.xpansion_mode == "cpp"
    assert launcher_params.other_options == ""

    launcher_params = apply_params(LauncherParametersDTO(xpansion=XpansionParametersDTO(adequacy_criterion=True)))
    assert launcher_params.xpansion_mode == "cpp"
    assert launcher_params.other_options == "adequacy_criterion"

    with pytest.raises(
        ValueError, match="Cannot launch a sensitivity analysis and an adequacy criterion one at the same time"
    ):
        XpansionParametersDTO(adequacy_criterion=True, sensitivity_mode=True)

    with pytest.raises(ValueError, match="Cannot give an output_id without a sensitivity analysis"):
        XpansionParametersDTO(output_id="output_id")


def test_oversubscribe(launcher_config: SlurmConfig) -> None:
    """
    `--oversubscribe` is added when the effective number of cores requested is at or below the
    admin-set threshold, and left off otherwise (or when no threshold is configured).
    """
    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        cache=Mock(),
    )
    apply_params = slurm_launcher._apply_params
    default_cores = launcher_config.nb_cores.default

    def runtime_config(threshold: int) -> LauncherRuntimeConfig:
        return LauncherRuntimeConfig(slurm=SlurmRuntimeConfig(oversubscribe_core_threshold=threshold))

    # No runtime config (or no threshold) -> never oversubscribe
    assert apply_params(LauncherParametersDTO(nb_cpu=1)).oversubscribe is False
    assert apply_params(LauncherParametersDTO(nb_cpu=1), LauncherRuntimeConfig()).oversubscribe is False

    # Requested cores below / equal to the threshold -> oversubscribe (inclusive)
    assert apply_params(LauncherParametersDTO(nb_cpu=1), runtime_config(12)).oversubscribe is True
    assert apply_params(LauncherParametersDTO(nb_cpu=12), runtime_config(12)).oversubscribe is True

    # Requested cores above the threshold -> no oversubscribe
    assert apply_params(LauncherParametersDTO(nb_cpu=12), runtime_config(11)).oversubscribe is False

    # Comparison uses the *effective* core count: unset nb_cpu resolves to the config default
    assert apply_params(LauncherParametersDTO(), runtime_config(default_cores)).oversubscribe is True
    assert apply_params(LauncherParametersDTO(), runtime_config(default_cores - 1)).oversubscribe is False

    # Out-of-range nb_cpu is clamped to the default before the comparison
    assert apply_params(LauncherParametersDTO(nb_cpu=999), runtime_config(default_cores)).oversubscribe is True


# noinspection PyUnresolvedReferences
@pytest.mark.parametrize(
    "version, launcher_called, job_status",
    [
        (SolverVersion.parse(840), True, JobStatus.RUNNING),
        (SolverVersion.parse(860), False, JobStatus.FAILED),
        pytest.param(
            SolverVersion.parse(999),
            False,
            JobStatus.FAILED,
            marks=pytest.mark.xfail(raises=VersionNotSupportedError, strict=True),
        ),
    ],
)
def test_run_study(
    launcher_config: SlurmConfig,
    version: SolverVersion,
    launcher_called: bool,
    job_status: JobStatus,
    admin_user: JWTUser,
) -> None:
    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        cache=Mock(),
    )

    object.__setattr__(slurm_launcher, "start", Mock())
    object.__setattr__(slurm_launcher, "_delete_workspace_file", Mock())

    job_id = str(uuid.uuid4())
    studies_in = slurm_launcher.local_workspace / "STUDIES_IN"
    study_dir = studies_in / job_id
    study_dir.mkdir(parents=True)
    study_antares_path = study_dir.joinpath("study.antares")
    study_antares_path.write_text(
        textwrap.dedent(
            """\
            [antares]
            version=1
            """
        )
    )

    # noinspection PyUnusedLocal
    def call_launcher_mock(arguments: Namespace, parameters: MainParameters) -> None:
        if launcher_called:
            slurm_launcher.data_repo_tinydb.save_study(StudyDTO(job_id))

    object.__setattr__(slurm_launcher, "_call_launcher", call_launcher_mock)

    # When the launcher is called
    study_uuid = str(uuid.uuid4())
    slurm_launcher._run_study(study_uuid, job_id, LauncherParametersDTO(), version, admin_user)

    # Check the results
    assert version in launcher_config.antares_versions_on_remote_server
    assert f"solver_version = {version:ddd}" in study_antares_path.read_text(encoding="utf-8")

    assert isinstance(slurm_launcher.callbacks.export_study, Mock)
    slurm_launcher.callbacks.export_study.assert_called_once()
    if job_status == JobStatus.RUNNING:
        assert isinstance(slurm_launcher.callbacks.update_status, Mock)
        slurm_launcher.callbacks.update_status.assert_not_called()
        assert isinstance(slurm_launcher.start, Mock)
        slurm_launcher.start.assert_called_once()
        assert isinstance(slurm_launcher._delete_workspace_file, Mock)
        slurm_launcher._delete_workspace_file.assert_called_once()
    else:
        assert isinstance(slurm_launcher.callbacks.update_status, Mock)
        slurm_launcher.callbacks.update_status.assert_called_once_with(ANY, JobStatus.FAILED, ANY, None)


def test_check_state(tmp_path: Path, launcher_config: SlurmConfig) -> None:
    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        cache=Mock(),
    )
    object.__setattr__(slurm_launcher, "_import_study_output", Mock())
    object.__setattr__(slurm_launcher, "_delete_workspace_file", Mock())
    object.__setattr__(slurm_launcher, "_remove_study_from_workspace_db", Mock())
    object.__setattr__(slurm_launcher, "stop", Mock())

    study1 = Mock()
    study1.done = True
    study1.name = "job_id1"
    study1.with_error = False
    study1.job_log_dir = tmp_path / "job_id1"

    study2 = Mock()
    study2.done = True
    study2.name = "job_id2"
    study2.with_error = True
    study2.job_log_dir = tmp_path / "job_id2"

    data_repo_tinydb = Mock()
    data_repo_tinydb.get_list_of_studies = Mock(return_value=[study1, study2])
    data_repo_tinydb.remove_study = Mock()

    slurm_launcher.launcher_params = Mock()
    slurm_launcher.launcher_args = Mock()
    slurm_launcher.data_repo_tinydb = data_repo_tinydb

    slurm_launcher._check_studies_state()

    # noinspection PyUnresolvedReferences
    assert isinstance(slurm_launcher.callbacks.update_status, Mock)
    assert slurm_launcher.callbacks.update_status.call_count == 2
    assert isinstance(slurm_launcher._import_study_output, Mock)
    assert slurm_launcher._import_study_output.call_count == 2
    assert isinstance(slurm_launcher._delete_workspace_file, Mock)
    assert slurm_launcher._delete_workspace_file.call_count == 4
    assert isinstance(slurm_launcher._remove_study_from_workspace_db, Mock)
    assert slurm_launcher._remove_study_from_workspace_db.call_count == 2
    assert isinstance(slurm_launcher.stop, Mock)
    slurm_launcher.stop.assert_called_once()


# noinspection PyUnresolvedReferences
def test_import_study_output(launcher_config: SlurmConfig, tmp_path: Path) -> None:
    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        use_private_workspace=False,
        cache=Mock(),
    )
    assert isinstance(slurm_launcher.callbacks.import_output, Mock)
    slurm_launcher.callbacks.import_output.return_value = "output"
    res = slurm_launcher._import_study_output("1", xpansion_mode=None, log_dir=None)
    slurm_launcher.callbacks.import_output.assert_called_once_with(
        job_id="1",
        output_path=launcher_config.local_workspace / "OUTPUT" / "1" / "output",
        additional_logs=SimulationLogs(None, None),
    )
    assert res == "output"

    link_dir = launcher_config.local_workspace / "OUTPUT" / "1" / "input" / "links"
    link_dir.mkdir(parents=True)
    link_file = link_dir / "something"
    link_file.write_text("hello")
    xpansion_dir = Path(launcher_config.local_workspace / "OUTPUT" / "1" / "user" / "expansion")
    xpansion_dir.mkdir(parents=True)
    xpansion_test_file = xpansion_dir / "something_else"
    xpansion_test_file.write_text("world")
    output_dir = launcher_config.local_workspace / "OUTPUT" / "1" / "output" / "output_name"
    output_dir.mkdir(parents=True)

    slurm_launcher._import_study_output("1", xpansion_mode=XpansionMode.R, log_dir=None)
    assert (output_dir / "results" / "something_else").exists()
    assert (output_dir / "results" / "something_else").read_text() == "world"

    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    log_info = log_dir / "antares-out-xxxx.txt"
    log_error = log_dir / "antares-err-xxxx.txt"
    log_info.touch()
    log_error.touch()
    slurm_launcher.callbacks.import_output.reset_mock()
    slurm_launcher._import_study_output("1", xpansion_mode=None, log_dir=str(log_dir))
    slurm_launcher.callbacks.import_output.assert_called_once_with(
        job_id="1",
        output_path=launcher_config.local_workspace / "OUTPUT" / "1" / "output",
        additional_logs=SimulationLogs(out=log_info, err=log_error),
    )


@patch("antarest.launcher.adapters.slurm_launcher.slurm_launcher.run_with")
def test_kill_job(
    run_with_mock: Any,
    tmp_path: Path,
    launcher_config: SlurmConfig,
) -> None:
    launch_id = "launch_id"
    mock_study = Mock()
    mock_study.name = launch_id
    mock_study.job_id = 42

    data_repo_tinydb_mock = Mock(spec=DataRepoTinydb)
    data_repo_tinydb_mock.get_list_of_studies.return_value = [mock_study]

    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=Mock(),
        event_bus=Mock(),
        use_private_workspace=False,
        cache=Mock(),
    )
    slurm_launcher.data_repo_tinydb = data_repo_tinydb_mock

    slurm_launcher.kill_job(job_id=launch_id)

    launcher_arguments = Namespace(
        antares_version=0,
        check_queue=False,
        job_id_to_kill=mock_study.job_id,
        json_ssh_config=None,
        log_dir=str(tmp_path / "LOGS"),
        n_cpu=launcher_config.nb_cores.default,
        output_dir=str(tmp_path / "OUTPUT"),
        post_processing=False,
        studies_in=str(tmp_path / "STUDIES_IN"),
        time_limit=launcher_config.time_limit.default * 3600,
        version=False,
        wait_mode=False,
        wait_time=launcher_config.default_wait_time,
        xpansion_mode=None,
        other_options=None,
        oversubscribe=False,
        run_at=None,
    )
    launcher_parameters = MainParameters(
        json_dir=Path(tmp_path),
        default_json_db_name=launcher_config.default_json_db_name,
        slurm_script_path=launcher_config.slurm_script_path,
        partition="fake_partition",
        antares_versions_on_remote_server=[
            SolverMinorVersion(v.major, v.minor) for v in launcher_config.antares_versions_on_remote_server
        ],
        default_ssh_dict={
            "username": launcher_config.username,
            "hostname": launcher_config.hostname,
            "port": launcher_config.port,
            "private_key_file": launcher_config.private_key_file,
            "key_password": launcher_config.key_password,
            "password": launcher_config.password,
        },
        db_primary_key="name",
    )

    run_with_mock.assert_called_with(launcher_arguments, launcher_parameters, show_banner=False)


@patch("antarest.launcher.adapters.slurm_launcher.slurm_launcher.run_with")
def test_launcher_workspace_init(run_with_mock: Any, tmp_path: Path, launcher_config: SlurmConfig) -> None:
    callbacks = Mock()

    slurm_launcher = SlurmLauncher(
        config=launcher_config,
        callbacks=callbacks,
        event_bus=Mock(),
        retrieve_existing_jobs=True,
        cache=Mock(),
        workspace_id="workspace-12",
    )
    workspaces = [p for p in tmp_path.iterdir() if p.is_dir() and p.name != LOG_DIR_NAME]
    assert workspaces[0] == tmp_path / "workspace-12"
    assert workspaces[0].is_dir()

    slurm_launcher.data_repo_tinydb.save_study(StudyDTO(path="some_path"))
    run_with_mock.assert_not_called()

    # will use existing private workspace
    SlurmLauncher(
        config=launcher_config,
        callbacks=callbacks,
        event_bus=Mock(),
        retrieve_existing_jobs=True,
        cache=Mock(),
        workspace_id="workspace-12",
    )
    workspaces = [p for p in tmp_path.iterdir() if p.is_dir() and p.name != LOG_DIR_NAME]
    assert len(workspaces) == 1
    assert workspaces[0] == tmp_path / "workspace-12"

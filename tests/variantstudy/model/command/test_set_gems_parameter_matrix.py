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

import numpy as np
import pytest

from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.model import STUDY_VERSION_8_8
from antarest.study.storage.variantstudy.model.command.replace_gems_component_parameter_matrix import (
    ReplaceGemsComponentParameterMatrix,
)
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from tests.study.dao.conftest import add_system_file_to_study_dao


def _command(
    dao: StudyDao, command_context: CommandContext, matrix: list[list[float]] | str
) -> ReplaceGemsComponentParameterMatrix:
    return ReplaceGemsComponentParameterMatrix(
        study_version=dao.get_version(),
        command_context=command_context,
        component_id="dsr",
        parameter_id="max_load",
        time_dependent=True,
        scenario_dependent=True,
        matrix=matrix,
    )


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_nominal_case(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    cmd = _command(dao, command_context, [[1.0, 2.0], [3.0, 4.0]])
    # The raw matrix is stored in the matrix service and replaced by its id
    assert isinstance(cmd.matrix, str)

    result = cmd.apply(dao)
    assert result.status is True
    assert np.array_equal(dao.get_parameter_series("dsr", "max_load").to_numpy(), [[1.0, 2.0], [3.0, 4.0]])

    dsr = next(c for c in dao.get_components() if c.id == "dsr")
    assert next(p for p in dsr.parameters if p.id == "max_load").value == cmd.matrix
    assert next(p for p in dsr.parameters if p.id == "max_load").time_dependent is True
    assert next(p for p in dsr.parameters if p.id == "max_load").scenario_dependent is True


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_dto_roundtrip_and_inner_matrices(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    cmd = _command(dao_10_2, command_context, [[1.0], [2.0]])
    matrix_id = cmd.matrix
    assert isinstance(matrix_id, str)

    dto = cmd.to_dto()
    assert dto.action == "replace_gems_parameter_matrix"
    assert dto.args == {
        "component_id": "dsr",
        "parameter_id": "max_load",
        "time_dependent": True,
        "scenario_dependent": True,
        "matrix": matrix_id,
    }
    assert cmd.get_inner_matrices().matrices == [matrix_id]

    # Replaying from the DTO with the stored matrix id gives the same command
    replayed = ReplaceGemsComponentParameterMatrix(
        study_version=dto.study_version, command_context=command_context, **dto.args
    )
    assert replayed.matrix == matrix_id


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_errors(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    dao = dao_10_2

    with pytest.raises(ValueError, match="GEMS is only available since version 10.2 and was 8.8"):
        ReplaceGemsComponentParameterMatrix(
            study_version=STUDY_VERSION_8_8,
            command_context=command_context,
            component_id="dsr",
            parameter_id="max_load",
            time_dependent=True,
            scenario_dependent=True,
            matrix=[[1.0]],
        )

    with pytest.raises(ValueError, match="does not exist"):
        _command(dao, command_context, "unknown_matrix_id")

    # Applying on a component that does not exist is reported as a failure
    cmd = _command(dao, command_context, [[1.0]])
    cmd.component_id = "unknown"
    result = cmd.apply(dao)
    assert result.status is False

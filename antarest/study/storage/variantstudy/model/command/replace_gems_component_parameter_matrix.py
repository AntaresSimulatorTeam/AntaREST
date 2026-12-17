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
from typing import Any, Self

from pydantic import model_validator
from typing_extensions import override

from antarest.matrixstore.model import MatrixData
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.model import STUDY_VERSION_10_2
from antarest.study.storage.variantstudy.business.utils import validate_matrix
from antarest.study.storage.variantstudy.model.command.common import (
    CommandName,
    CommandOutput,
    InnerMatrices,
    command_succeeded,
)
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command_listener.command_listener import ICommandListener
from antarest.study.storage.variantstudy.model.model import CommandDTO


class ReplaceGemsComponentParameterMatrix(ICommand):
    """
    Command used to replace the matrix referenced by a time-/scenario-dependent GEMS component parameter.
    """

    command_name: CommandName = CommandName.REPLACE_GEMS_PARAMETER_MATRIX

    component_id: str
    parameter_id: str
    time_dependent: bool
    scenario_dependent: bool
    matrix: list[list[MatrixData]] | str  # raw matrix values, or an already-stored matrix id when replayed

    @model_validator(mode="after")
    def _validate(self) -> Self:
        if self.study_version < STUDY_VERSION_10_2:
            raise ValueError(f"GEMS is only available since version 10.2 and was {self.study_version}")
        self.matrix = validate_matrix(self.matrix, {"command_context": self.command_context})
        return self

    @override
    def _apply_dao(self, study_dao: StudyDao, listener: ICommandListener | None = None) -> CommandOutput[Any]:
        assert isinstance(self.matrix, str)
        study_dao.set_parameter_series(
            self.component_id, self.parameter_id, self.time_dependent, self.scenario_dependent, self.matrix
        )
        return command_succeeded(
            message=f"Matrix for parameter '{self.parameter_id}' of component '{self.component_id}' updated"
            " successfully",
            result=None,
        )

    @override
    def to_dto(self) -> CommandDTO:
        return CommandDTO(
            action=self.command_name.value,
            args={
                "component_id": self.component_id,
                "parameter_id": self.parameter_id,
                "time_dependent": self.time_dependent,
                "scenario_dependent": self.scenario_dependent,
                "matrix": self.matrix,
            },
            study_version=self.study_version,
        )

    @override
    def get_inner_matrices(self) -> InnerMatrices:
        assert isinstance(self.matrix, str)
        return InnerMatrices(matrices=[self.matrix])

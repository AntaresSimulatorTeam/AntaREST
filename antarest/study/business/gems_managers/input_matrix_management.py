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
from polars import DataFrame

from antarest.core.exceptions import GemsInvalidParameterValue, GemsParameterValueIsConstantButShouldNotBe
from antarest.matrixstore.model import MatrixData
from antarest.study.business.study_interface import StudyInterface
from antarest.study.storage.variantstudy.model.command.set_gems_parameter_matrix import SetGemsParameterMatrix
from antarest.study.storage.variantstudy.model.command_context import CommandContext


class GemsInputMatrixManagement:
    """
    Interface for managing input matrices in the study.
    """

    def __init__(self, command_context: CommandContext) -> None:
        self._command_context = command_context

    def get_gems_matrix(self, study: StudyInterface, component_id: str, parameter_id: str) -> DataFrame:
        """
        Fetches the input matrix related to a GEMS component parameter for a given study.

        Args:
            study (StudyInterface): The interface of the study.
            component_id (str): The ID of the GEMS component.
            parameter_id (str): The ID of the GEMS parameter.

        Returns:
            The input matrix as a DataFrame.
        """
        return study.get_study_dao().get_parameter_series(component_id, parameter_id)

    def set_gems_matrix(
        self,
        study: StudyInterface,
        component_id: str,
        parameter_id: str,
        time_dependent: bool,
        scenario_dependent: bool,
        matrix: list[list[MatrixData]],
    ) -> None:
        """
        Replaces the input matrix related to a GEMS component parameter for a given study, and updates
        its time-/scenario-dependent flags.

        Args:
            study (StudyInterface): The interface of the study.
            component_id (str): The ID of the GEMS component.
            parameter_id (str): The ID of the GEMS parameter.
            time_dependent (bool): Whether the parameter is time-dependent.
            scenario_dependent (bool): Whether the parameter is scenario-dependent.
            matrix (list[list[MatrixData]]): The new matrix value.
        """
        if not time_dependent and not scenario_dependent:
            raise GemsInvalidParameterValue(
                f"Parameter '{parameter_id}' must be time- and/or scenario-dependent to hold a matrix value"
            )

        # Ensures the component/parameter exists (and that GEMS is available for this study), reusing the
        # read-only DAO check. A constant value is fine here, since we're about to replace it with a matrix.
        try:
            study.get_study_dao().get_parameter_series(component_id, parameter_id)
        except GemsParameterValueIsConstantButShouldNotBe:
            pass

        command = SetGemsParameterMatrix(
            component_id=component_id,
            parameter_id=parameter_id,
            time_dependent=time_dependent,
            scenario_dependent=scenario_dependent,
            matrix=matrix,
            command_context=self._command_context,
            study_version=study.version,
        )
        study.add_commands([command])

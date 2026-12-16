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

from abc import ABC, abstractmethod

from polars import DataFrame

from antarest.study.business.model.gems.system import GemsComponent, GemsSystem


class ReadOnlyGemsSystemDao(ABC):
    @abstractmethod
    def get_system(self) -> GemsSystem | None:
        raise NotImplementedError()

    @abstractmethod
    def get_components(self) -> list[GemsComponent]:
        raise NotImplementedError()

    @abstractmethod
    def does_component_parameter_exist(self, component_id: str, parameter_id: str) -> bool:
        raise NotImplementedError()

    @abstractmethod
    def are_parameter_flags_valid(
        self, component_id: str, parameter_id: str, time_dependent: bool, scenario_dependent: bool
    ) -> bool:
        """
        Checks that both time_dependent and scenario_dependent flags are valid for a given parameter of a component.
        Here is the rule that each flag must follow:
        - if the value of the flag is True in the model, il can either be True or False in the component
        - if the value of the flag is False in the model, it must be False in the component
        """
        raise NotImplementedError()

    @abstractmethod
    def get_parameter_series(self, component_id: str, parameter_id: str) -> DataFrame:
        """
        Returns the matrix referenced by a time-/scenario-dependent parameter.

        Raises `GemsParameterNotFound` if the component/parameter does not exist, and
        `GemsInvalidParameterValue` if the parameter is a constant (not a matrix).
        """
        raise NotImplementedError()


class GemsSystemDao(ReadOnlyGemsSystemDao):
    @abstractmethod
    def save_system(self, system: GemsSystem) -> None:
        """
        This method can only be used to add a system file to a study, not to replace it.
        """
        raise NotImplementedError()

    @abstractmethod
    def save_components(self, components: list[GemsComponent]) -> None:
        raise NotImplementedError()

    @abstractmethod
    def set_parameter_series(
        self,
        component_id: str,
        parameter_id: str,
        time_dependent: bool,
        scenario_dependent: bool,
        matrix_id: str,
    ) -> None:
        """
        Raises `GemsParameterNotFound` if the component/parameter does not exist, and
        `GemsInvalidParameterValue` if `time_dependent` and `scenario_dependent` are both `False`
        (a matrix value requires the parameter to be time- and/or scenario-dependent).
        """
        raise NotImplementedError()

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
from typing import Any

from antarest.study.business.model.gems.library import GemsLibrary, VariableType
from antarest.study.storage.rawstudy.model.filesystem.config.gems.common import GemsFileData


class _GemsPortTypeFieldFileData(GemsFileData):
    id: str | None = None


class _GemsAreaConnectionFileData(GemsFileData):
    injection_to_balance: str | None = None
    spillage_bound: str | None = None
    unsupplied_energy_bound: str | None = None


class _GemsThermalCapacityConnectionFileData(GemsFileData):
    capacity_field: str | None = None


class _GemsPortTypeFileData(GemsFileData):
    id: str | None = None
    description: str | None = None
    fields: list[_GemsPortTypeFieldFileData] | None = None
    area_connection: _GemsAreaConnectionFileData | None = None
    thermal_capacity_connection: _GemsThermalCapacityConnectionFileData | None = None


class _GemsModelsPropertiesFileData(GemsFileData):
    id: str | None = None


class _GemsModelsParametersFileData(GemsFileData):
    id: str | None = None
    time_dependent: bool | None = None
    scenario_dependent: bool | None = None


class _GemsModelsPortsFileData(GemsFileData):
    id: str | None = None
    type: str | None = None


class _GemsModelConstraintsFileData(GemsFileData):
    id: str | None = None
    expression: str | None = None


class _GemsModelObjectiveContributionsFileData(GemsFileData):
    id: str | None = None
    expression: str | None = None


class _GemsModelVariablesFileData(GemsFileData):
    id: str | None = None
    variable_type: VariableType | None = None
    lower_bound: str | float | None = None
    upper_bound: str | float | None = None


class _GemsModelsFileData(GemsFileData):
    id: str | None = None
    description: str | None = None
    taxonomy_category: str | None = None
    properties: list[_GemsModelsPropertiesFileData] | None = None
    parameters: list[_GemsModelsParametersFileData] | None = None
    ports: list[_GemsModelsPortsFileData] | None = None
    constraints: list[_GemsModelConstraintsFileData] | None = None
    objective_contributions: list[_GemsModelObjectiveContributionsFileData] | None = None
    variables: list[_GemsModelVariablesFileData] | None = None
    binding_constraints: Any | None = None
    extra_outputs: Any | None = None
    port_field_definitions: Any | None = None


class GemsLibraryFileData(GemsFileData):
    """
    GEMS library parsed from a `input/model-libraries/*.yml` file.
    """

    id: str | None = None
    description: str | None = None
    version: str | None = None
    taxonomy: str | None = None
    port_types: list[_GemsPortTypeFileData] | None = None
    models: list[_GemsModelsFileData] | None = None

    def to_model(self) -> GemsLibrary:
        return GemsLibrary.model_validate(self.model_dump(exclude_unset=True))

    @classmethod
    def from_model(cls, library: GemsLibrary, *, exclude_unset: bool = False) -> "GemsLibraryFileData":
        return cls.model_validate(library.model_dump(exclude_unset=exclude_unset))


def parse_gems_library(data: Any) -> GemsLibrary:
    return GemsLibraryFileData.model_validate(data).to_model()


def serialize_gems_library(
    library: GemsLibrary, *, exclude_unset: bool = False, exclude_none: bool = False
) -> dict[str, Any]:
    file_data = GemsLibraryFileData.from_model(library, exclude_unset=exclude_unset)
    return file_data.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)

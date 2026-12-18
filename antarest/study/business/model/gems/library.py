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
import math
from enum import StrEnum
from typing import Annotated, Any, TypeAlias

from pydantic import BeforeValidator, ConfigDict, Field

from antarest.core.model import GemsId
from antarest.study.business.model.gems.base import GemsBaseModel


class _GemsPortTypeField(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str


class _GemsAreaConnection(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    injection_to_balance: str | None = None
    spillage_bound: str | None = None
    unsupplied_energy_bound: str | None = None


class _GemsThermalCapacityConnection(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    capacity_field: str


class _GemsPortType(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: GemsId
    description: str | None = None
    fields: list[_GemsPortTypeField] = Field(default_factory=list)
    area_connection: _GemsAreaConnection | None = None
    thermal_capacity_connection: _GemsThermalCapacityConnection | None = None


class _GemsModelsProperties(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str


class _GemsModelsParameters(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    time_dependent: bool = True
    scenario_dependent: bool = True


class _GemsModelsPorts(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: str


class VariableType(StrEnum):
    CONTINUOUS = "continuous"
    INTEGER = "integer"
    BINARY = "binary"


class _GemsModelConstraints(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")
    id: GemsId
    expression: str


class _GemsModelObjectiveContributions(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")
    id: GemsId
    expression: str


def _validate_bound(value: str | float | None) -> str | float | None:
    """
    The bounds are saved as strings inside DB even if the value is a float.
    So, they need to be converted to float when deserializing them inside the YAML file.
    """
    if not isinstance(value, str):
        return value
    try:
        number = float(value)
    except ValueError:
        return value
    return number if math.isfinite(number) else value


VariablesBound: TypeAlias = Annotated[str | float | None, BeforeValidator(_validate_bound)]


class _GemsModelVariables(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: GemsId
    variable_type: VariableType
    lower_bound: VariablesBound = None
    upper_bound: VariablesBound = None


class _GemsModels(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: GemsId
    description: str | None = None
    taxonomy_category: str = Field(min_length=1)
    properties: list[_GemsModelsProperties] = Field(default_factory=list)
    parameters: list[_GemsModelsParameters] = Field(default_factory=list)
    ports: list[_GemsModelsPorts] = Field(default_factory=list)
    constraints: list[_GemsModelConstraints] = Field(default_factory=list)
    objective_contributions: list[_GemsModelObjectiveContributions] = Field(default_factory=list)
    variables: list[_GemsModelVariables] = Field(default_factory=list)

    # These fields are not used in the current implementation
    # That's why they are treated as unknown data
    binding_constraints: Any | None = None
    extra_outputs: Any | None = None
    port_field_definitions: Any | None = None


class GemsLibrary(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    description: str | None = None
    version: str | None = None
    taxonomy: str = Field(min_length=1)
    port_types: list[_GemsPortType] = Field(default_factory=list)
    models: list[_GemsModels] = Field(default_factory=list)

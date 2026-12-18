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

from antarest.study.business.model.gems.system import GemsSystem, IntegerStrategyHeuristicId, IntegerStrategyId
from antarest.study.storage.rawstudy.model.filesystem.config.gems.common import GemsFileData


class _GemsParametersFileData(GemsFileData):
    id: str | None = None
    time_dependent: bool | None = None
    scenario_dependent: bool | None = None
    value: float | str | None = None


class _GemsPropertiesFileData(GemsFileData):
    id: str | None = None
    value: str | None = None


class _IntegerStrategyFileData(GemsFileData):
    id: IntegerStrategyId | None = None
    heuristic_id: IntegerStrategyHeuristicId | None = None


class _GemsComponentFileData(GemsFileData):
    id: str | None = None
    model: str | None = None
    scenario_group: str | None = None
    integer_strategy: _IntegerStrategyFileData | None = None
    parameters: list[_GemsParametersFileData] | None = None
    properties: list[_GemsPropertiesFileData] | None = None


class _GemsComponentConnectionFileData(GemsFileData):
    component1: str | None = None
    component2: str | None = None
    port1: str | None = None
    port2: str | None = None


class _GemsAreaConnectionFileData(GemsFileData):
    component: str | None = None
    port: str | None = None
    area: str | None = None


class _GemsThermalComponentFileData(GemsFileData):
    area: str | None = None
    cluster_id: str | None = None


class _GemsThermalCapacityConnectionFileData(GemsFileData):
    component: str | None = None
    port: str | None = None
    thermal_component: _GemsThermalComponentFileData | None = None


class GemsSystemFileData(GemsFileData):
    """
    GEMS system parsed from the `input/system.yml` file.
    """

    id: str | None = None
    description: str | None = None
    components: list[_GemsComponentFileData] | None = None
    connections: list[_GemsComponentConnectionFileData] | None = None
    area_connections: list[_GemsAreaConnectionFileData] | None = None
    thermal_capacity_connections: list[_GemsThermalCapacityConnectionFileData] | None = None

    def to_model(self) -> GemsSystem:
        return GemsSystem.model_validate(self.model_dump(exclude_unset=True))

    @classmethod
    def from_model(cls, system: GemsSystem, *, exclude_unset: bool = False) -> "GemsSystemFileData":
        return cls.model_validate(system.model_dump(exclude_unset=exclude_unset))


def parse_gems_system(data: Any) -> GemsSystem:
    return GemsSystemFileData.model_validate(data).to_model()


def serialize_gems_system(
    system: GemsSystem, *, exclude_unset: bool = False, exclude_none: bool = False
) -> dict[str, Any]:
    file_data = GemsSystemFileData.from_model(system, exclude_unset=exclude_unset)
    return file_data.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)

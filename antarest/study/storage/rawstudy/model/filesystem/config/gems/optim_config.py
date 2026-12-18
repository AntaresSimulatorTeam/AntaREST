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

from antarest.study.business.model.gems.optim_config import (
    GemsDecompositionLocation,
    GemsHeuristicElementType,
    GemsHeuristicId,
    GemsOptimConfig,
    GemsOutOfBoundsMode,
    GemsResolutionMode,
    SolverName,
)
from antarest.study.storage.rawstudy.model.filesystem.config.gems.common import GemsFileData


class _GemsTimeScopeFileData(GemsFileData):
    first_time_step: int | None = None
    last_time_step: int | None = None


class _GemsScenarioScopeFileData(GemsFileData):
    include: list[int | str] | None = None
    exclude: list[int | str] | None = None


class _GemsSolverOptionsFileData(GemsFileData):
    name: SolverName | None = None
    logs: bool | None = None
    parameters: str | None = None


class _GemsResolutionFileData(GemsFileData):
    mode: GemsResolutionMode | None = None
    block_length: int | None = None
    block_overlap: int | None = None
    carry_over_length: int | None = None


class _GemsOutOfBoundsConstraintFileData(GemsFileData):
    id: str | None = None
    mode: GemsOutOfBoundsMode | None = None


class _GemsOutOfBoundsProcessingFileData(GemsFileData):
    constraints: list[_GemsOutOfBoundsConstraintFileData] | None = None


class _GemsDecompositionElementFileData(GemsFileData):
    id: str | None = None
    location: GemsDecompositionLocation | None = None


class _GemsModelDecompositionFileData(GemsFileData):
    variables: list[_GemsDecompositionElementFileData] | None = None
    constraints: list[_GemsDecompositionElementFileData] | None = None
    objective_contributions: list[_GemsDecompositionElementFileData] | None = None


class _GemsHeuristicElementFileData(GemsFileData):
    heuristic_element: str | None = None
    id: str | None = None
    type: GemsHeuristicElementType | None = None


class _GemsHeuristicFileData(GemsFileData):
    id: GemsHeuristicId | None = None
    inputs: list[_GemsHeuristicElementFileData] | None = None
    outputs: list[_GemsHeuristicElementFileData] | None = None


class _GemsOptimConfigModelFileData(GemsFileData):
    id: str | None = None
    out_of_bounds_processing: _GemsOutOfBoundsProcessingFileData | None = None
    model_decomposition: _GemsModelDecompositionFileData | None = None
    heuristics: list[_GemsHeuristicFileData] | None = None


class GemsOptimConfigFileData(GemsFileData):
    """
    GEMS optimization configuration parsed from the `input/optim-config.yml` file.
    """

    time_scope: _GemsTimeScopeFileData | None = None
    scenario_scope: _GemsScenarioScopeFileData | None = None
    solver_options: _GemsSolverOptionsFileData | None = None
    resolution: _GemsResolutionFileData | None = None
    models: list[_GemsOptimConfigModelFileData] | None = None

    def to_model(self) -> GemsOptimConfig:
        return GemsOptimConfig.model_validate(self.model_dump(exclude_unset=True))

    @classmethod
    def from_model(cls, optim_config: GemsOptimConfig, *, exclude_unset: bool = False) -> "GemsOptimConfigFileData":
        return cls.model_validate(optim_config.model_dump(exclude_unset=exclude_unset))


def parse_gems_optim_config(data: Any) -> GemsOptimConfig:
    return GemsOptimConfigFileData.model_validate(data).to_model()


def serialize_gems_optim_config(
    optim_config: GemsOptimConfig, *, exclude_unset: bool = False, exclude_none: bool = False
) -> dict[str, Any]:
    file_data = GemsOptimConfigFileData.from_model(optim_config, exclude_unset=exclude_unset)
    return file_data.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)

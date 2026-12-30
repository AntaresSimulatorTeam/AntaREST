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

from pydantic import ConfigDict, Field, field_validator

from antarest.core.serde import AntaresBaseModel
from antarest.study.business.model.xpansion_model import (
    Master,
    Solver,
    UcType,
    XpansionAdequacyCriterion,
    XpansionAdequacyPattern,
    XpansionSensitivitySettings,
    XpansionSettings,
)

##########################
# Settings part
##########################


class XpansionSettingsFileData(AntaresBaseModel):
    """
    Xpansion settings data parsed from INI file.
    """

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    master: Master = Field(default=Master.INTEGER)
    uc_type: UcType = Field(default=UcType.EXPANSION_FAST)
    optimality_gap: float = Field(default=1, ge=0)
    relative_gap: float = Field(default=1e-6, ge=0)
    relaxed_optimality_gap: float = Field(default=1e-5, ge=0)
    max_iteration: int = Field(default=1000, gt=0)
    solver: Solver = Field(default=Solver.XPRESS)
    log_level: int = Field(default=0, ge=0, le=3)
    separation_parameter: float = Field(default=0.5, gt=0, le=1)
    batch_size: int = Field(default=96, ge=0)
    yearly_weights: str = Field(default="", alias="yearly-weights")
    additional_constraints: str = Field(default="", alias="additional-constraints")
    timelimit: int = Field(default=172800, ge=0)  # 48 hours in seconds
    master_solution_tolerance: float = Field(default=1e-4, ge=0)
    cut_coefficient_tolerance: float = Field(default=5e-3, ge=0)

    @field_validator("max_iteration", mode="before")
    def validate_max_iteration(cls, data: Any) -> Any:
        if isinstance(data, str) and data.lower() == "+inf":
            data = 1000
        return data

    def to_model(self) -> XpansionSettings:
        return XpansionSettings.model_validate(self.model_dump())

    @classmethod
    def from_model(cls, settings: XpansionSettings) -> "XpansionSettingsFileData":
        return cls.model_validate(settings.model_dump(exclude={"sensitivity_config"}))


def parse_xpansion_settings(data: Any) -> XpansionSettings:
    return XpansionSettingsFileData.model_validate(data).to_model()


def serialize_xpansion_settings(settings: XpansionSettings) -> dict[str, Any]:
    data = XpansionSettingsFileData.from_model(settings).model_dump(mode="json", by_alias=True)
    # Exclude `yearly-weights` and `additional-constraints` if they are an empty str
    for field in ["yearly-weights", "additional-constraints"]:
        if not data[field]:
            del data[field]
    return data


class XpansionSensitivitySettingsFileData(AntaresBaseModel):
    """
    Xpansion sensitivity settings data parsed from INI file.
    """

    model_config = ConfigDict(extra="forbid")

    epsilon: float = Field(default=0, ge=0)
    projection: list[str] = Field(default_factory=list)
    capex: bool = Field(default=False)

    def to_model(self) -> XpansionSensitivitySettings:
        return XpansionSensitivitySettings.model_validate(self.model_dump())

    @classmethod
    def from_model(cls, settings: XpansionSensitivitySettings) -> "XpansionSensitivitySettingsFileData":
        return cls.model_validate(settings.model_dump())


def parse_xpansion_sensitivity_settings(data: Any) -> XpansionSensitivitySettings:
    return XpansionSensitivitySettingsFileData.model_validate(data).to_model()


def serialize_xpansion_sensitivity_settings(settings: XpansionSensitivitySettings) -> dict[str, Any]:
    return XpansionSensitivitySettingsFileData.from_model(settings).model_dump(by_alias=True)


##########################
# Adequacy criterion part
##########################


class XpansionAdequacyCriterionFileData(AntaresBaseModel):
    """
    Xpansion sensitivity criterion data parsed from YAML file.
    """

    model_config = ConfigDict(extra="forbid")

    stopping_threshold: float = Field(default=1e6, ge=0)
    criterion_count_threshold: float = Field(default=1, ge=0)
    patterns: list[XpansionAdequacyPattern] = Field(default_factory=list)

    def to_model(self) -> XpansionAdequacyCriterion:
        return XpansionAdequacyCriterion.model_validate(self.model_dump())

    @classmethod
    def from_model(cls, criterion: XpansionAdequacyCriterion) -> "XpansionAdequacyCriterionFileData":
        return cls.model_validate(criterion.model_dump())


def parse_xpansion_adequacy_criterion(data: Any) -> XpansionAdequacyCriterion:
    return XpansionAdequacyCriterionFileData.model_validate(data).to_model()


def serialize_xpansion_adequacy_criterion(criterion: XpansionAdequacyCriterion) -> dict[str, Any]:
    excludes = set() if criterion.patterns else {"patterns"}
    return XpansionAdequacyCriterionFileData.from_model(criterion).model_dump(by_alias=True, exclude=excludes)

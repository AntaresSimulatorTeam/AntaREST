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

from collections import Counter
from enum import StrEnum

from pydantic import ConfigDict, Field, field_validator

from antarest.core.model import GemsId
from antarest.study.business.model.gems.base import GemsBaseModel


class GemsAggregationOperator(StrEnum):
    SUM = "sum"
    AVG = "avg"


class _GemsCatalogLocation(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    taxonomy_category: str


class _GemsCatalogTerm(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    taxonomy_category: str
    output_id: str
    location_port: str | None = None


class _GemsCatalogBreakdown(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str


class _GemsCatalogFilter(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str
    value: str


class _GemsCatalogMetric(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    terms: list[_GemsCatalogTerm] = Field(default_factory=list)
    terms_operator: GemsAggregationOperator
    time_operator: GemsAggregationOperator
    breakdown: list[_GemsCatalogBreakdown] | None = None
    filter: _GemsCatalogFilter | None = None


class GemsCatalog(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: GemsId
    taxonomy: str
    location: _GemsCatalogLocation
    metrics_definition: list[_GemsCatalogMetric] = Field(default_factory=list)

    @field_validator("metrics_definition")
    @classmethod
    def no_duplicate_metrics(cls, metrics: list[_GemsCatalogMetric]) -> list[_GemsCatalogMetric]:
        duplicates = [metric_id for metric_id, count in Counter(metric.id for metric in metrics).items() if count > 1]
        if duplicates:
            raise ValueError(f"Duplicate metric IDs in catalog: {', '.join(duplicates)}")
        return metrics

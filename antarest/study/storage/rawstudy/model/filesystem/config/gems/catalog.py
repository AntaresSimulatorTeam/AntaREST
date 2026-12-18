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

from antarest.study.business.model.gems.catalog import GemsAggregationOperator, GemsCatalog
from antarest.study.storage.rawstudy.model.filesystem.config.gems.common import GemsFileData


class _GemsCatalogLocationFileData(GemsFileData):
    taxonomy_category: str | None = None


class _GemsCatalogTermFileData(GemsFileData):
    taxonomy_category: str | None = None
    output_id: str | None = None
    location_port: str | None = None


class _GemsCatalogBreakdownFileData(GemsFileData):
    key: str | None = None


class _GemsCatalogFilterFileData(GemsFileData):
    key: str | None = None
    value: str | None = None


class _GemsCatalogMetricFileData(GemsFileData):
    id: str | None = None
    terms: list[_GemsCatalogTermFileData] | None = None
    terms_operator: GemsAggregationOperator | None = None
    time_operator: GemsAggregationOperator | None = None
    breakdown: list[_GemsCatalogBreakdownFileData] | None = None
    filter: _GemsCatalogFilterFileData | None = None


class GemsCatalogFileData(GemsFileData):
    """
    GEMS catalog parsed from a `input/catalogs/*.yaml` file.
    """

    id: str | None = None
    taxonomy: str | None = None
    location: _GemsCatalogLocationFileData | None = None
    metrics_definition: list[_GemsCatalogMetricFileData] | None = None

    def to_model(self) -> GemsCatalog:
        return GemsCatalog.model_validate(self.model_dump(exclude_unset=True))

    @classmethod
    def from_model(cls, catalog: GemsCatalog, *, exclude_unset: bool = False) -> "GemsCatalogFileData":
        return cls.model_validate(catalog.model_dump(exclude_unset=exclude_unset))


def parse_gems_catalog(data: Any) -> GemsCatalog:
    return GemsCatalogFileData.model_validate(data).to_model()


def serialize_gems_catalog(
    catalog: GemsCatalog, *, exclude_unset: bool = False, exclude_none: bool = False
) -> dict[str, Any]:
    file_data = GemsCatalogFileData.from_model(catalog, exclude_unset=exclude_unset)
    return file_data.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)

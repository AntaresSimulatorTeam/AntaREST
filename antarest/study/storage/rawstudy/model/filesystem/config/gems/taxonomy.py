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

from antarest.study.business.model.gems.taxonomy import GemsTaxonomy
from antarest.study.storage.rawstudy.model.filesystem.config.gems.common import GemsFileData


class _GemsCategoriesFileData(GemsFileData):
    id: str | None = None
    parent_category: str | None = None
    variables: Any | None = None
    parameters: Any | None = None
    ports: Any | None = None
    extra_outputs: Any | None = None
    properties: Any | None = None
    binding_constraints: Any | None = None


class GemsTaxonomyFileData(GemsFileData):
    """
    GEMS taxonomy parsed from the `input/taxonomy.yml` file.
    """

    id: str | None = None
    description: str | None = None
    categories: list[_GemsCategoriesFileData] | None = None

    def to_model(self) -> GemsTaxonomy:
        return GemsTaxonomy.model_validate(self.model_dump(exclude_unset=True))

    @classmethod
    def from_model(cls, taxonomy: GemsTaxonomy, *, exclude_unset: bool = False) -> "GemsTaxonomyFileData":
        return cls.model_validate(taxonomy.model_dump(exclude_unset=exclude_unset))


def parse_gems_taxonomy(data: Any) -> GemsTaxonomy:
    return GemsTaxonomyFileData.model_validate(data).to_model()


def serialize_gems_taxonomy(
    taxonomy: GemsTaxonomy, *, exclude_unset: bool = False, exclude_none: bool = False
) -> dict[str, Any]:
    file_data = GemsTaxonomyFileData.from_model(taxonomy, exclude_unset=exclude_unset)
    return file_data.model_dump(mode="json", by_alias=True, exclude_unset=exclude_unset, exclude_none=exclude_none)

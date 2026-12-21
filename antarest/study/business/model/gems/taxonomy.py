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

from pydantic import ConfigDict, Field

from antarest.study.business.model.gems.base import GemsBaseModel


class _GemsCategories(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    parent_category: str | None = None

    # These fields are not used in the current implementation
    # That's why they are treated as unknown data
    variables: Any | None = None
    parameters: Any | None = None
    ports: Any | None = None
    extra_outputs: Any | None = None
    properties: Any | None = None
    binding_constraints: Any | None = None


class GemsTaxonomy(GemsBaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    description: str | None = None
    categories: list[_GemsCategories] = Field(default_factory=list)

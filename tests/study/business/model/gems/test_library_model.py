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

import pytest
from pydantic import ValidationError

from antarest.study.business.model.gems.library import GemsLibrary


def _library_content() -> dict[str, Any]:
    return {
        "id": "lib",
        "taxonomy": "my_taxonomy",
        "models": [{"id": "model1", "taxonomy-category": "cat1"}],
    }


@pytest.mark.parametrize("value", ["__omitted__", ""])
def test_taxonomy_is_required(value: Any) -> None:
    content = _library_content()
    if value == "__omitted__":
        del content["taxonomy"]
    else:
        content["taxonomy"] = value
    with pytest.raises(ValidationError, match="taxonomy"):
        GemsLibrary.model_validate(content)


@pytest.mark.parametrize("value", ["__omitted__", ""])
def test_taxonomy_category_is_required(value: Any) -> None:
    content = _library_content()
    if value == "__omitted__":
        del content["models"][0]["taxonomy-category"]
    else:
        content["models"][0]["taxonomy-category"] = value
    with pytest.raises(ValidationError, match="taxonomy-category"):
        GemsLibrary.model_validate(content)

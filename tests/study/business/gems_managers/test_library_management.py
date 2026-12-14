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

from unittest.mock import Mock

import pytest

from antarest.core.exceptions import GemsLibraryNotFound, GemsModelNotFound
from antarest.study.business.gems_managers.library_management import GemsLibraryManager
from antarest.study.business.model.gems.library import GemsLibrary


def _study(library: GemsLibrary | None) -> Mock:
    study = Mock()
    study.get_study_dao.return_value.get_library.return_value = library
    return study


def test_get_model() -> None:
    library = GemsLibrary.model_validate(
        {
            "id": "lib",
            "taxonomy": "tax",
            "models": [
                {
                    "id": "model1",
                    "taxonomy-category": "cat",
                    "parameters": [{"id": "p1"}],
                    "variables": [{"id": "v1", "variable-type": "continuous"}],
                }
            ],
        }
    )
    manager = GemsLibraryManager()

    model = manager.get_model(_study(library), "lib", "model1")
    assert model.id == "model1"
    assert [p.id for p in model.parameters] == ["p1"]
    assert [v.id for v in model.variables] == ["v1"]

    with pytest.raises(GemsModelNotFound):
        manager.get_model(_study(library), "lib", "unknown")
    with pytest.raises(GemsLibraryNotFound):
        manager.get_model(_study(library), "other", "model1")
    with pytest.raises(GemsLibraryNotFound):
        manager.get_model(_study(None), "lib", "model1")

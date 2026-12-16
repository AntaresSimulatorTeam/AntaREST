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

from antarest.core.exceptions import GemsLibraryNotFound, GemsModelAlreadyExists, GemsModelNotFound
from antarest.study.business.gems_managers.library_management import GemsLibraryManager
from antarest.study.business.model.gems.library import GemsLibrary, GemsModel
from antarest.study.model import STUDY_VERSION_10_2
from antarest.study.storage.variantstudy.model.command.create_gems_model import CreateGemsModel
from antarest.study.storage.variantstudy.model.command.update_gems_model import UpdateGemsModel
from antarest.study.storage.variantstudy.model.command_context import CommandContext


def _study(library: GemsLibrary | None) -> Mock:
    study = Mock()
    study.version = STUDY_VERSION_10_2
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
    manager = GemsLibraryManager(Mock())

    model = manager.get_model(_study(library), "lib", "model1")
    assert model.id == "model1"
    assert [p.id for p in model.parameters] == ["p1"]
    assert [v.id for v in model.variables] == ["v1"]

    study_with_lib = _study(library)
    study_without_lib = _study(None)

    with pytest.raises(GemsModelNotFound):
        manager.get_model(study_with_lib, "lib", "unknown")
    with pytest.raises(GemsLibraryNotFound):
        manager.get_model(study_with_lib, "other", "model1")
    with pytest.raises(GemsLibraryNotFound):
        manager.get_model(study_without_lib, "lib", "model1")


def _library() -> GemsLibrary:
    return GemsLibrary.model_validate(
        {"id": "lib", "taxonomy": "tax", "models": [{"id": "model1", "taxonomy-category": "cat"}]}
    )


def test_create_model(command_context: CommandContext) -> None:
    manager = GemsLibraryManager(command_context)
    study = _study(_library())
    new_model = GemsModel.model_validate({"id": "model2", "taxonomy-category": "cat"})

    manager.create_model(study, "lib", new_model)
    [command] = study.add_commands.call_args.args[0]
    assert isinstance(command, CreateGemsModel)
    assert command.library_id == "lib"
    assert command.model == new_model

    # Errors
    study = _study(_library())
    with pytest.raises(GemsModelAlreadyExists):
        manager.create_model(study, "lib", GemsModel.model_validate({"id": "model1", "taxonomy-category": "cat"}))
    with pytest.raises(GemsLibraryNotFound):
        manager.create_model(study, "other", new_model)
    study.add_commands.assert_not_called()


def test_edit_model(command_context: CommandContext) -> None:
    manager = GemsLibraryManager(command_context)
    study = _study(_library())
    edited = GemsModel.model_validate({"id": "model1", "description": "new", "taxonomy-category": "cat"})

    result = manager.edit_model(study, "lib", edited)
    [command] = study.add_commands.call_args.args[0]
    assert isinstance(command, UpdateGemsModel)
    assert command.library_id == "lib"
    assert command.model == edited
    assert result.id == "model1"

    # Errors
    study = _study(_library())
    with pytest.raises(GemsModelNotFound):
        manager.edit_model(study, "lib", GemsModel.model_validate({"id": "unknown", "taxonomy-category": "cat"}))
    with pytest.raises(GemsLibraryNotFound):
        manager.edit_model(study, "other", edited)
    study.add_commands.assert_not_called()

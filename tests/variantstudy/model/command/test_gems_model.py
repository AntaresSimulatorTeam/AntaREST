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

import pytest

from antarest.study.business.model.gems.library import GemsModel
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.storage.variantstudy.model.command.create_gems_model import CreateGemsModel
from antarest.study.storage.variantstudy.model.command.update_gems_model import UpdateGemsModel
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from tests.study.dao.conftest import add_library_file_to_study_dao


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_create_and_update_model(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    dao = dao_10_2
    version = dao.get_version()
    add_library_file_to_study_dao(dao)
    library = dao.get_library()
    assert library is not None
    category = library.models[0].taxonomy_category
    initial_ids = [m.id for m in library.models]

    # Create
    model = GemsModel.model_validate({"id": "new_model", "taxonomy-category": category, "parameters": [{"id": "p1"}]})
    cmd = CreateGemsModel(study_version=version, command_context=command_context, library_id=library.id, model=model)
    assert cmd.apply(dao).status is True

    library = dao.get_library()
    assert library is not None
    assert sorted(m.id for m in library.models) == sorted([*initial_ids, "new_model"])
    created = next(m for m in library.models if m.id == "new_model")
    assert [p.id for p in created.parameters] == ["p1"]

    # Update
    updated_model = GemsModel.model_validate(
        {
            "id": "new_model",
            "description": "updated",
            "taxonomy-category": category,
            "parameters": [{"id": "p2"}, {"id": "p3"}],
            "variables": [{"id": "v1", "variable-type": "continuous"}],
        }
    )
    update_cmd = UpdateGemsModel(
        study_version=version, command_context=command_context, library_id=library.id, model=updated_model
    )
    assert update_cmd.apply(dao).status is True

    library = dao.get_library()
    assert library is not None
    assert len(library.models) == len(initial_ids) + 1
    updated = next(m for m in library.models if m.id == "new_model")
    assert updated.description == "updated"
    assert sorted(p.id for p in updated.parameters) == ["p2", "p3"]
    assert [v.id for v in updated.variables] == ["v1"]

    # Round trip through the DTO
    dto = update_cmd.to_dto()
    assert isinstance(dto.args, dict)
    assert dto.args["library_id"] == library.id
    assert dto.args["model"]["taxonomy-category"] == category


@pytest.mark.parametrize("command_class", [CreateGemsModel, UpdateGemsModel])
def test_version_validation(command_context: CommandContext, command_class: type) -> None:
    from antarest.study.model import STUDY_VERSION_8_8

    model = GemsModel.model_validate({"id": "m", "taxonomy-category": "cat"})
    with pytest.raises(ValueError, match="only available since version 10.2"):
        command_class(study_version=STUDY_VERSION_8_8, command_context=command_context, library_id="lib", model=model)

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
from typing import Self

from pydantic import model_validator
from typing_extensions import override

from antarest.core.exceptions import GemsLibraryNotFound, GemsModelAlreadyExists
from antarest.study.business.model.gems.library import GemsModel
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.model import STUDY_VERSION_10_2
from antarest.study.storage.variantstudy.model.command.common import (
    CommandName,
    CommandOutput,
    command_succeeded,
)
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command_listener.command_listener import ICommandListener
from antarest.study.storage.variantstudy.model.model import CommandDTO


class CreateGemsModel(ICommand):
    """
    Command used to create a GEMS model inside a library
    """

    command_name: CommandName = CommandName.CREATE_GEMS_MODEL

    library_id: str
    model: GemsModel

    @model_validator(mode="after")
    def _validate_against_version(self) -> Self:
        if self.study_version < STUDY_VERSION_10_2:
            raise ValueError(f"GEMS libraries are only available since version 10.2 and was {self.study_version}")
        return self

    @override
    def _apply_dao(self, study_dao: StudyDao, listener: ICommandListener | None = None) -> CommandOutput[None]:
        library = study_dao.get_library()
        if library is None or library.id != self.library_id:
            raise GemsLibraryNotFound(f"Library {self.library_id} does not exist for study {study_dao.get_study_id()}")

        if any(m.id == self.model.id for m in library.models):
            raise GemsModelAlreadyExists(f"Model {self.model.id} already exists in library {self.library_id}")

        study_dao.save_model(self.library_id, self.model)
        return command_succeeded(message=f"Gems model {self.model.id} created successfully", result=None)

    @override
    def to_dto(self) -> CommandDTO:
        return CommandDTO(
            action=self.command_name.value,
            args={
                "library_id": self.library_id,
                "model": self.model.model_dump(mode="json", by_alias=True, exclude_unset=True),
            },
            study_version=self.study_version,
        )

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
from antarest.core.exceptions import GemsLibraryNotFound, GemsModelAlreadyExists, GemsModelNotFound
from antarest.study.business.model.gems.library import GemsLibrary, GemsModel
from antarest.study.business.study_interface import StudyInterface
from antarest.study.storage.variantstudy.model.command.create_gems_model import CreateGemsModel
from antarest.study.storage.variantstudy.model.command.update_gems_model import UpdateGemsModel
from antarest.study.storage.variantstudy.model.command_context import CommandContext


def _get_library(library_id: str, study: StudyInterface) -> GemsLibrary:
    library = study.get_study_dao().get_library()
    if library is None or library.id != library_id:
        raise GemsLibraryNotFound(f"Library '{library_id}' not found in study '{study.id}'")
    return library


class GemsLibraryManager:
    def __init__(self, command_context: CommandContext) -> None:
        self._command_context = command_context

    def get_model(self, study: StudyInterface, library_id: str, model_id: str) -> GemsModel:
        library = _get_library(library_id, study)

        for model in library.models:
            if model.id == model_id:
                return model
        raise GemsModelNotFound(f"Model '{model_id}' not found in library '{library_id}'")

    def edit_model(self, study: StudyInterface, library_id: str, model: GemsModel) -> GemsModel:
        existing_model = self.get_model(study, library_id, model.id)
        assert existing_model is not None

        command = UpdateGemsModel(
            library_id=library_id, model=model, command_context=self._command_context, study_version=study.version
        )
        study.add_commands([command])
        return model

    def create_model(self, study: StudyInterface, library_id: str, new_model: GemsModel) -> GemsModel:
        library = _get_library(library_id, study)
        if any(model.id == new_model.id for model in library.models):
            raise GemsModelAlreadyExists(f"Model '{new_model.id}' already exists in library '{library_id}'")

        command = CreateGemsModel(
            library_id=library_id, model=new_model, command_context=self._command_context, study_version=study.version
        )
        study.add_commands([command])
        return new_model

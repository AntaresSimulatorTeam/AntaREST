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
from typing_extensions import override

from antarest.core.config import Config
from antarest.core.interfaces.cache import ICache
from antarest.core.remote.remote_executor import IRemoteExecutor
from antarest.output.storage.file.abstract_storage import AbstractFileOutputStorage
from antarest.output.storage.file.outputs_provider import IFileOutputsProvider
from antarest.output.storage.file.repository import FileOutputGemsViewsRepository, FileOutputVariablesRepository
from antarest.output.storage.output_storage import OutputStorageType


class OutOfStudyFileOutputStorage(AbstractFileOutputStorage):
    """
    Implementation based on outputs stored in antares-solver file format.
    Outputs will be stored outside studies, in separated folders named after their studies all in the same parent dir.
    """

    def __init__(
        self,
        outputs_provider: IFileOutputsProvider,
        cache: ICache,
        config: Config,
        remote_executor: IRemoteExecutor,
        variables_repository: FileOutputVariablesRepository,
        gems_views_repository: FileOutputGemsViewsRepository,
    ) -> None:
        super().__init__(
            outputs_provider,
            cache,
            config,
            remote_executor,
            variables_repository,
            gems_views_repository,
            OutputStorageType.OUT_OF_STUDY_FILE_TREE,
        )

    @override
    @property
    def storage_type(self) -> OutputStorageType:
        return OutputStorageType.OUT_OF_STUDY_FILE_TREE

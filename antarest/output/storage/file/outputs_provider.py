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
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from antarest.core.exceptions import OutputNotFound
from antarest.core.utils.archives import ArchiveFormat
from antarest.core.utils.utils import is_path_safe


@dataclass(frozen=True)
class FileStudyOutputs:
    """
    The implementation based on outputs stored as files requires the following information to work with a study.

    Attributes:
        outputs_path: path to the study outputs directory.
        study_workspace: name of the study workspace.
    """

    outputs_path: Path
    study_workspace: str


class IFileOutputsProvider(ABC):
    """
    Responsible for mapping study ID to file output information.
    """

    @abstractmethod
    def get_outputs(self, study_id: str) -> FileStudyOutputs: ...


def get_output_path(outputs_root: Path, output_name: str) -> Path:
    """
    Path for an unarchived output.
    """
    return outputs_root / output_name


def get_archived_output_path(outputs_root: Path, output_name: str) -> Path:
    """
    Path for an archived output. Only zip is currently supported.
    """
    return outputs_root / f"{output_name}{ArchiveFormat.ZIP}"


def is_output_archived(outputs_root: Path, output_id: str) -> bool:
    output_path = get_output_path(outputs_root, output_id)
    if output_path.is_dir():
        return False
    archive_path = get_archived_output_path(outputs_root, output_id)
    if archive_path.is_file():
        return True
    raise OutputNotFound(output_id)


def require_unarchived_output_path(outputs_provider: IFileOutputsProvider, study_id: str, output_id: str) -> Path:
    outputs_path = outputs_provider.get_outputs(study_id).outputs_path
    output_path = get_output_path(outputs_path, output_id)
    # The output must be a direct child of the study outputs (and not the outptus folder itself)
    if output_id in {"", "."} or not is_path_safe(outputs_path, output_id) or not output_path.is_dir():
        raise OutputNotFound(output_id)
    return output_path

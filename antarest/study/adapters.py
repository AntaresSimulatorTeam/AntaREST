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
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from typing_extensions import override

from antarest.output.model.download import MatrixIndex
from antarest.output.service import OutputService
from antarest.output.storage.output_storage import OutputDetails, OutputMetadata
from antarest.study.archive_service import IArchiveOutputsAccess
from antarest.study.model import MatrixFrequency
from antarest.study.service import IOutputsAccess
from antarest.study.storage.rawstudy.model.filesystem.inode import OriginalFile


class IStudyOutputsAccess(IOutputsAccess, IArchiveOutputsAccess):
    pass


def adapt_output_service_to_study_service(output_service: OutputService) -> IStudyOutputsAccess:
    """
    Creates a small wrapper of the output service to provides basic operations on outputs to study service.
    """

    class OutputServiceAdapter(IStudyOutputsAccess):
        @override
        def list_outputs(self, study_id: str) -> list[OutputMetadata]:
            return list(output_service.list_outputs(study_id))

        @override
        def get_outputs_details(self, study_id: str) -> dict[str, OutputDetails]:
            return {o.name: o for o in output_service.get_output_details(study_id)}

        @override
        def copy_output(self, src_study_id: str, target_study_id: str, output_id: str) -> None:
            return output_service.copy_output(src_study_id, target_study_id, output_id)

        @override
        def delete_output(self, study_id: str, output_id: str) -> None:
            # Only used to delete a study, which is allowed for archived ones.
            output_service.delete_output(study_id, output_id, allow_archived_study=True)

        @override
        def write_output_to_dir(self, study_id: str, output_id: str, parent_dir: Path) -> None:
            output_service.write_output_to_dir(study_id, output_id, parent_dir)

        @override
        def archive_output(self, study_id: str, output_id: str) -> None:
            output_service.archive_output(study_id, output_id)

        @override
        def on_study_unarchived(self, study_id: str) -> None:
            output_service.on_study_unarchived(study_id)

        @override
        def has_outputs_newer_than(self, study_id: str, date: datetime) -> bool:
            return output_service.has_outputs_newer_than(study_id, date)

        @override
        def get_disk_usage(self, study_id: str, output_id: str) -> int:
            return output_service.get_disk_usage(study_id, output_id)

        @override
        def import_outputs(self, outputs_dir: Path, study_id: str) -> None:
            output_service.import_outputs(outputs_dir, study_id)

        @override
        def get_output_time_index(self, study_id: str, output_id: str, frequency: MatrixFrequency) -> MatrixIndex:
            return output_service.get_output_time_index(study_id, output_id, frequency)

        @override
        def get_output_raw_content(self, study_id: str, output_id: str, url: list[str], formatted: bool) -> Any:
            return output_service.get_output_raw_content(study_id, output_id, url, formatted)

        @override
        def get_output_matrix_as_dataframe(
            self, study_id: str, output_id: str, url: list[str], frequency: MatrixFrequency
        ) -> pd.DataFrame:
            return output_service.get_matrix_as_dataframe(study_id, output_id, url, frequency)

        @override
        def get_output_original_file(self, study_id: str, output_id: str, url: list[str]) -> OriginalFile:
            return output_service.get_original_file(study_id, output_id, url)

    return OutputServiceAdapter()

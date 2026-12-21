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
from pydantic import ConfigDict

from antarest.core.serde import AntaresBaseModel
from antarest.core.utils.string import to_kebab_case


class GemsFileData(AntaresBaseModel):
    """
    Base class of the GEMS file data: mirrors a GEMS model with the kebab-case keys of the files.

    The file data classes hold no business validation: it is done by the GEMS models.
    Unknown keys are kept as is, so that the GEMS models decide whether they are ignored or rejected.
    """

    model_config = ConfigDict(alias_generator=to_kebab_case, populate_by_name=True, extra="allow")

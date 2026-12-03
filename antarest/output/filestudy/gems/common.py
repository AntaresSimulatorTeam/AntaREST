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

"""
GEMS views files of an output, as written by the Simulator and the GEMS views builder:

    <output>/views/input/view_config_*.yml                              one file per view
    <output>/views/output/<view_id>--<aggregation_id>--<timestamp>.parquet
"""

from pathlib import Path

from antarest.core.exceptions import GemsViewMatrixNotFound, InvalidGemsViewData
from antarest.output.model.output_type import GEMS_VIEWS_DIR

METRIC_ID_COL = "metric_id"
METRIC_LOCATION_COL = "metric_location"
BREAKDOWN_PROPERTIES_COL = "breakdown_properties"
VIEW_DATE_COL = "view_date"
SCENARIO_ID_COL = "scenario_id"
METRIC_VALUE_COL = "metric_value"
SCENARIO_STAT_COL = "scenario_stat"


def list_view_config_files(output_dir: Path) -> list[Path]:
    """
    Returns the view config files, sorted by name.
    """
    return sorted((output_dir / GEMS_VIEWS_DIR / "input").glob("view_config_*.yml"))


def get_business_views_file(
    output_dir: Path, view_id: str, aggregation_id: str, extra_suffix: str | None = None
) -> Path:
    """
    Returns the Business View file based on the function args.
    We assume that there is only one file that matches the pattern.

    Args:
        output_dir: The directory where the Business views are stored.
        view_id: The id of the view.
        aggregation_id: The id of the aggregation.
        extra_suffix: Used when the Simulator generates multiple business Views for each step of the Simulation.
    """
    prefix = f"{view_id}--{aggregation_id}--{extra_suffix or ''}"
    output_views_dir = output_dir / GEMS_VIEWS_DIR / "output"
    matches = [file for file in output_views_dir.glob("*.parquet") if file.name.startswith(prefix)]

    # Nominal case
    if len(matches) == 1:
        return matches[0]

    # Case where the file simply does not exist
    if not matches:
        raise GemsViewMatrixNotFound(
            f"No file for the aggregation pattern '{aggregation_id}' of view '{view_id}' in output '{output_dir.name}'"
        )

    # Two cases:
    # 1- The Simulator generated files for each step of the Simulation, and asked for the one with no suffix.
    # In this case, we return the one with no suffix, i.e. the one with the shortest name
    # 2- The user ran manually the GVB with the same output suffix and imported it in the app (really unlikely to happen).
    # AntaresWeb does not handle this case
    if extra_suffix is not None:
        raise InvalidGemsViewData(prefix, "multiple parquet files found")
    return min(matches, key=lambda file: len(file.name))

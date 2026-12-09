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

import re
from pathlib import Path

from antarest.core.exceptions import GemsViewMatrixNotFound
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
    file_name = f"{view_id}--{aggregation_id}"
    if extra_suffix:
        file_name += f"--{extra_suffix}"
    file_path = output_dir / GEMS_VIEWS_DIR / "output" / f"{file_name}.parquet"

    if not file_path.exists():
        raise GemsViewMatrixNotFound(
            f"No file for the aggregation pattern '{aggregation_id}' of view '{view_id}' in output '{output_dir.name}'"
        )

    return file_path


_PROPERTIES_REGEX = re.compile(r"\{\s*\((.*)\)\s*\}", re.DOTALL)  # '{(' ... ')}'
_PAIR_SEPARATOR_REGEX = re.compile(r"\)\s*,\s*\(")  # '), ('
_KEY_VALUE_REGEX = re.compile(r"([^,]+),(.*)", re.DOTALL)  # 'key, value' (value may contain commas/parentheses)


def parse_breakdown_properties(content: str) -> dict[str, str]:
    """
    Assumes the content is a string representing breakdown properties enclosed in curly braces.
    Such as `{(key1,value1),(key2,value2)}` or '{}'.
    Returns a dictionary where each key-value pair is extracted from the content.
    Such as {"key1": "value1", "key2": "value2"} or {}.

    Raises:
        ValueError: if the content does not follow the expected pattern.
    """
    content = content.strip()
    if content in ("", "{}"):
        return {}

    match = _PROPERTIES_REGEX.fullmatch(content)
    if not match:
        raise ValueError(f"Invalid breakdown properties, expected '{{(key, value), ...}}': {content}")

    result: dict[str, str] = {}
    for pair in _PAIR_SEPARATOR_REGEX.split(match.group(1)):
        key_value = _KEY_VALUE_REGEX.fullmatch(pair)
        if not key_value:
            raise ValueError(f"Invalid breakdown property, expected '(key, value)': ({pair})")
        result[key_value.group(1).strip()] = key_value.group(2).strip()
    return result

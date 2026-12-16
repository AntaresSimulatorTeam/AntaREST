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
Extraction of the GEMS views metadata of an output (file layout in `common`).
"""
import time
from pathlib import Path

import polars as pl

from antarest.core.exceptions import InvalidGemsViewData
from antarest.output.gems.common import (
    BREAKDOWN_PROPERTIES_COL,
    METRIC_ID_COL,
    METRIC_LOCATION_COL,
    get_business_views_file,
    list_view_config_files,
    parse_breakdown_properties,
)
from antarest.output.model.gems_views import (
    GemsAggregationPattern,
    GemsBreakdownProperties,
    GemsMetricLocation,
    GemsTaxonomyViews,
    GemsViewLocations,
    ViewId,
)
from antarest.study.business.model.gems.view import GemsViewConfig
from antarest.study.storage.rawstudy.model.filesystem.yaml_file_node import YAMLReader



def parse_gems_view_configs(output_dir: Path) -> list[GemsViewConfig]:
    """
    Parses the configuration of every view of the output, sorted by file name.

    Raises:
        InvalidGemsViewData: if a config file is invalid.
    """
    configs = []
    for config_path in list_view_config_files(output_dir):
        try:
            configs.append(GemsViewConfig.model_validate(YAMLReader().read(config_path)["view"]))
        except Exception as e:
            raise InvalidGemsViewData(config_path.name, "the file is not a valid view config") from e
    return configs


def read_metric_locations(output_dir: Path, view_config: GemsViewConfig) -> list[GemsMetricLocation]:
    """
    Returns the sorted, distinct locations (areas, links...) found in the files built for the given view.
    """
    metric_locations_found: list[str] = []
    result = []
    for aggregation in view_config.aggregations_patterns:
        parquet_path = get_business_views_file(output_dir, view_config.id, aggregation.id)
        # Lazy scan: only `metric_location`, `breakdown_properties` and `metric_id` columns are actually read from the file
        df = (
            pl.scan_parquet(parquet_path, glob=False)
            .select(METRIC_LOCATION_COL, METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
            .filter(
                ~pl.col(METRIC_LOCATION_COL).is_in(metric_locations_found)
            )  # A metric_location cannot have different metric_ids  depending on the aggregation
            .unique()
            .collect(engine="streaming")
            .sort(METRIC_LOCATION_COL, METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
        )
        # location -> metric_id -> breakdown key -> values
        by_location: dict[str, dict[str, dict[str, list[str]]]] = {}
        for metric_location, metric_id, breakdown in df.iter_rows():
            properties = by_location.setdefault(metric_location, {}).setdefault(metric_id, {})
            for key, value in parse_breakdown_properties(breakdown).items():
                values = properties.setdefault(key, [])
                if value not in values:
                    values.append(value)
        for metric_location, metric_ids in by_location.items():
            result.append(
                GemsMetricLocation(
                    id=metric_location,
                    metric_ids={
                        metric_id: [GemsBreakdownProperties(key=k, values=v) for k, v in props.items()]
                        for metric_id, props in metric_ids.items()
                    },
                )
            )
        metric_locations_found.extend(by_location)

    return sorted(result, key=lambda metric: metric.id)


def read_metric_locations_ai(output_dir: Path, view_config: GemsViewConfig) -> list[GemsMetricLocation]:
    """
    Returns the sorted, distinct locations (areas, links...) found in the files built for the given view.
    """
    metric_locations_found: list[str] = []
    result = []
    for aggregation in view_config.aggregations_patterns:
        parquet_path = get_business_views_file(output_dir, view_config.id, aggregation.id)
        # First pass: only the `metric_location` column is read to get its distinct values.
        # A metric_location cannot have different metric_ids depending on the aggregation, so already found ones are skipped.
        metric_locations = (
            pl.scan_parquet(parquet_path, glob=False)
            .select(METRIC_LOCATION_COL)
            .filter(~pl.col(METRIC_LOCATION_COL).is_in(metric_locations_found))
            .unique()
            .collect(engine="streaming")[METRIC_LOCATION_COL].to_list()
        )
        if not metric_locations:
            continue
        # Then the file is processed one metric_location at a time, so that only a part of the rows is handled per pass.
        # Each part is consumed right away (no concatenation), so only one part is kept in memory at a time.
        # Locations are processed in sorted order and each part is sorted, which gives the same order as a global sort.
        # location -> metric_id -> breakdown key -> values
        start = time.time()
        by_location: dict[str, dict[str, dict[str, list[str]]]] = {}
        for current_location in sorted(metric_locations):
            part = (
                pl.scan_parquet(parquet_path, glob=False)
                .filter(pl.col(METRIC_LOCATION_COL) == current_location)
                .select(METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
                .unique()
                .collect(engine="streaming")
                .sort(METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
            )
            location_properties = by_location.setdefault(current_location, {})
            for metric_id, breakdown in part.iter_rows():
                properties = location_properties.setdefault(metric_id, {})
                for key, value in parse_breakdown_properties(breakdown).items():
                    values = properties.setdefault(key, [])
                    if value not in values:
                        values.append(value)
        for metric_location, metric_ids in by_location.items():
            result.append(
                GemsMetricLocation(
                    id=metric_location,
                    metric_ids={
                        metric_id: [GemsBreakdownProperties(key=k, values=v) for k, v in props.items()]
                        for metric_id, props in metric_ids.items()
                    },
                )
            )
        metric_locations_found.extend(by_location)
        end = time.time()
        print(f"Processed aggregation took in {end - start:.2f} seconds")

    return sorted(result, key=lambda metric: metric.id)


def extract_gems_views(output_dir: Path) -> list[GemsTaxonomyViews]:
    """
    Returns the views of the output grouped by taxonomy category, with the locations available for each view.
    """
    views_by_taxonomy: dict[str, dict[ViewId, GemsViewLocations]] = {}
    for view_config in parse_gems_view_configs(output_dir):

        """start = time.time()
        a = read_metric_locations_ai(output_dir, view_config)
        end = time.time()
        print(f"Read AI in {end - start:.2f} seconds")"""

        start = time.time()
        a = read_metric_locations(output_dir, view_config)
        end = time.time()
        print(f"Read classic in {end - start:.2f} seconds")

        aggregation_patterns = [
            GemsAggregationPattern(
                id=aggregation.id, scenario=aggregation.scenario, time_granularity=aggregation.time_granularity
            )
            for aggregation in view_config.aggregations_patterns
        ]
        views_by_taxonomy.setdefault(view_config.taxonomy_category, {})[view_config.id] = GemsViewLocations(
            metrics_location=a, aggregation_patterns=aggregation_patterns
        )
    return [GemsTaxonomyViews(taxonomy=taxonomy, view_ids=views) for taxonomy, views in views_by_taxonomy.items()]

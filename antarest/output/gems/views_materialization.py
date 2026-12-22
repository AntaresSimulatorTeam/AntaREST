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
        # Single pass over the file: only the 3 needed columns are read. They are cast to Categorical so that
        # `unique()` hashes small integer codes instead of full strings (the columns have few distinct values).
        lf = (
            pl.scan_parquet(parquet_path, glob=False)
            .select(
                pl.col(METRIC_LOCATION_COL, METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
                .cast(pl.Categorical)
                .filter(
                    ~pl.col(METRIC_LOCATION_COL).cast(pl.String).is_in(metric_locations_found)
                )  # A metric_location cannot have different metric_ids depending on the aggregation
            )
            .unique()
            .collect(engine="streaming")
            .cast(pl.String)
            .sort(METRIC_LOCATION_COL, METRIC_ID_COL, BREAKDOWN_PROPERTIES_COL)
        )
        # Each distinct breakdown string is parsed only once
        parsed_breakdowns: dict[str, dict[str, str]] = {}
        # location -> metric_id -> breakdown key -> values (dict used as an ordered set)
        by_location: dict[str, dict[str, dict[str, dict[str, None]]]] = {}
        for metric_location, metric_id, breakdown in lf.iter_rows():
            properties = by_location.setdefault(metric_location, {}).setdefault(metric_id, {})
            parsed = parsed_breakdowns.get(breakdown)
            if parsed is None:
                parsed = parsed_breakdowns[breakdown] = parse_breakdown_properties(breakdown)
            for key, value in parsed.items():
                properties.setdefault(key, {})[value] = None
        for metric_location, metric_ids in by_location.items():
            result.append(
                GemsMetricLocation(
                    id=metric_location,
                    metric_ids={
                        metric_id: [GemsBreakdownProperties(key=k, values=list(v)) for k, v in props.items()]
                        for metric_id, props in metric_ids.items()
                    },
                )
            )
        metric_locations_found.extend(by_location)

    return sorted(result, key=lambda metric: metric.id)


def extract_gems_views(output_dir: Path) -> list[GemsTaxonomyViews]:
    """
    Returns the views of the output grouped by taxonomy category, with the locations available for each view.
    """
    views_by_taxonomy: dict[str, dict[ViewId, GemsViewLocations]] = {}
    for view_config in parse_gems_view_configs(output_dir):
        locations = read_metric_locations(output_dir, view_config)
        aggregation_patterns = [
            GemsAggregationPattern(
                id=aggregation.id, scenario=aggregation.scenario, time_granularity=aggregation.time_granularity
            )
            for aggregation in view_config.aggregations_patterns
        ]
        views_by_taxonomy.setdefault(view_config.taxonomy_category, {})[view_config.id] = GemsViewLocations(
            metrics_location=locations, aggregation_patterns=aggregation_patterns
        )
    return [GemsTaxonomyViews(taxonomy=taxonomy, view_ids=views) for taxonomy, views in views_by_taxonomy.items()]

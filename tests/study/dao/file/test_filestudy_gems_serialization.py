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
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from antarest.study.business.model.gems.base import GemsBaseModel
from antarest.study.business.model.gems.catalog import GemsCatalog
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.business.model.gems.optim_config import GemsOptimConfig
from antarest.study.business.model.gems.scenario_builder import GemsScenarioBuilder
from antarest.study.business.model.gems.system import GemsComponent, GemsSystem
from antarest.study.business.model.gems.taxonomy import GemsTaxonomy
from antarest.study.dao.file.file_study_gems_serialization import dump_gems_file, parse_gems_file
from antarest.study.storage.rawstudy.model.filesystem.yaml_file_node import YAMLReader

ASSETS_PATH = Path(__file__).parents[1] / "assets" / "gems"

GEMS_FILES: list[tuple[type[GemsBaseModel], str, str | None]] = [
    (GemsSystem, "system/system.yml", "system"),
    (GemsLibrary, "libraries/8_1_simulator_nr_tests.yml", "library"),
    (GemsTaxonomy, "taxonomy/taxonomy.yml", "taxonomy"),
    (GemsCatalog, "catalogs/antares_legacy_area_catalog.yml", "catalog"),
    (GemsOptimConfig, "optim-config/frontal.yml", None),
    (GemsOptimConfig, "optim-config/sequential.yml", None),
    (GemsOptimConfig, "optim-config/parallel.yml", None),
    (GemsOptimConfig, "optim-config/benders.yml", None),
]


def _read_gems_file(relative_path: str, root_key: str | None) -> dict[str, Any]:
    content = YAMLReader().read(ASSETS_PATH / relative_path)
    return content[root_key] if root_key else content


def _all_keys(content: Any) -> set[str]:
    if isinstance(content, dict):
        return set(content).union(*(_all_keys(value) for value in content.values()))
    if isinstance(content, list):
        return set().union(*(_all_keys(value) for value in content))
    return set()


@pytest.mark.parametrize("model_class, relative_path, root_key", GEMS_FILES)
def test_gems_file_roundtrip(model_class: type[GemsBaseModel], relative_path: str, root_key: str | None) -> None:
    content = _read_gems_file(relative_path, root_key)
    model = parse_gems_file(model_class, content)

    if model_class is GemsSystem:
        # Area ids are lowercased, as Antares Simulator does
        for connection in content["area-connections"]:
            connection["area"] = connection["area"].lower()
    assert dump_gems_file(model, exclude_unset=True) == content


@pytest.mark.parametrize("model_class, relative_path, root_key", GEMS_FILES)
def test_api_uses_camel_case(model_class: type[GemsBaseModel], relative_path: str, root_key: str | None) -> None:
    model = parse_gems_file(model_class, _read_gems_file(relative_path, root_key))
    dumped = model.model_dump(mode="json", by_alias=True)

    assert {key for key in _all_keys(dumped) if "-" in key or "_" in key} == set()
    assert model_class.model_validate(dumped) == model


def test_system_aliases() -> None:
    system = parse_gems_file(GemsSystem, _read_gems_file("system/system.yml", "system"))
    dumped = system.model_dump(mode="json", by_alias=True, exclude_none=True)

    assert {"areaConnections", "thermalCapacityConnections"} <= set(dumped)
    component = dumped["components"][0]
    assert component["integerStrategy"] == {"id": "heuristic", "heuristicId": "fast"}
    assert component["parameters"][0] == {
        "id": "curtailment_price",
        "timeDependent": False,
        "scenarioDependent": False,
        "value": 10,
    }
    assert dumped["thermalCapacityConnections"][0]["thermalComponent"] == {"area": "west", "clusterId": "gas_cluster"}


def test_free_form_content_is_kept_as_is() -> None:
    content = {
        "id": "taxonomy",
        "categories": [{"id": "balance", "parent-category": "root", "variables": [{"my-key": 1, "my_key": 2}]}],
    }
    taxonomy = parse_gems_file(GemsTaxonomy, content)

    assert taxonomy.categories[0].parent_category == "root"
    assert taxonomy.categories[0].variables == [{"my-key": 1, "my_key": 2}]
    assert dump_gems_file(taxonomy, exclude_unset=True) == content


def test_unknown_system_keys_are_kept_as_is() -> None:
    content = {"id": "system", "components": [], "my-extra-key": {"nested-key": 1}}
    system = parse_gems_file(GemsSystem, content)

    assert dump_gems_file(system, exclude_unset=True) == content


def test_kebab_case_is_only_accepted_in_files() -> None:
    content = {"id": "component", "model": "library.model", "scenario-group": "sg1"}
    assert parse_gems_file(GemsComponent, content).scenario_group == "sg1"

    # The models themselves only know the camelCase aliases
    with pytest.raises(ValidationError, match="scenario-group"):
        GemsComponent.model_validate(content)


def test_models_inside_dictionaries_are_renamed() -> None:
    scenario_builder = GemsScenarioBuilder.model_validate(
        {"scenarioGroups": {"my_group": [{"mcScenario": 0, "timeSeriesIndex": 1}]}}
    )
    # The dictionary keys are data, they are not renamed
    content = {"scenario-groups": {"my_group": [{"mc-scenario": 0, "time-series-index": 1}]}}

    assert dump_gems_file(scenario_builder) == content
    assert parse_gems_file(GemsScenarioBuilder, content) == scenario_builder


def test_file_errors_refer_to_the_api_aliases() -> None:
    content = {"id": "component", "model": "library.model", "integer-strategy": {"id": "unknown"}}
    with pytest.raises(ValidationError, match=r"integerStrategy\.id"):
        parse_gems_file(GemsComponent, content)

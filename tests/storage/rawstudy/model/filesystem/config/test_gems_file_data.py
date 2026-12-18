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
from typing import Any, Callable

import pytest
from pydantic import ValidationError

from antarest.study.business.model.gems.base import GemsBaseModel
from antarest.study.business.model.gems.catalog import GemsCatalog
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.business.model.gems.optim_config import GemsOptimConfig
from antarest.study.business.model.gems.system import GemsComponent, GemsSystem
from antarest.study.business.model.gems.taxonomy import GemsTaxonomy
from antarest.study.storage.rawstudy.model.filesystem.config.gems.catalog import (
    parse_gems_catalog,
    serialize_gems_catalog,
)
from antarest.study.storage.rawstudy.model.filesystem.config.gems.library import (
    parse_gems_library,
    serialize_gems_library,
)
from antarest.study.storage.rawstudy.model.filesystem.config.gems.optim_config import (
    parse_gems_optim_config,
    serialize_gems_optim_config,
)
from antarest.study.storage.rawstudy.model.filesystem.config.gems.system import parse_gems_system, serialize_gems_system
from antarest.study.storage.rawstudy.model.filesystem.config.gems.taxonomy import (
    parse_gems_taxonomy,
    serialize_gems_taxonomy,
)
from antarest.study.storage.rawstudy.model.filesystem.yaml_file_node import YAMLReader

ASSETS_PATH = Path(__file__).parents[5] / "study" / "dao" / "assets" / "gems"

GEMS_FILES: list[tuple[type[GemsBaseModel], Callable[..., Any], Callable[..., Any], str, str | None]] = [
    (GemsSystem, parse_gems_system, serialize_gems_system, "system/system.yml", "system"),
    (GemsLibrary, parse_gems_library, serialize_gems_library, "libraries/8_1_simulator_nr_tests.yml", "library"),
    (GemsTaxonomy, parse_gems_taxonomy, serialize_gems_taxonomy, "taxonomy/taxonomy.yml", "taxonomy"),
    (GemsCatalog, parse_gems_catalog, serialize_gems_catalog, "catalogs/antares_legacy_area_catalog.yml", "catalog"),
    (GemsOptimConfig, parse_gems_optim_config, serialize_gems_optim_config, "optim-config/frontal.yml", None),
    (GemsOptimConfig, parse_gems_optim_config, serialize_gems_optim_config, "optim-config/sequential.yml", None),
    (GemsOptimConfig, parse_gems_optim_config, serialize_gems_optim_config, "optim-config/parallel.yml", None),
    (GemsOptimConfig, parse_gems_optim_config, serialize_gems_optim_config, "optim-config/benders.yml", None),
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


@pytest.mark.parametrize("model_class, parse, serialize, relative_path, root_key", GEMS_FILES)
def test_gems_file_roundtrip(
    model_class: type[GemsBaseModel],
    parse: Callable[[Any], GemsBaseModel],
    serialize: Callable[..., dict[str, Any]],
    relative_path: str,
    root_key: str | None,
) -> None:
    content = _read_gems_file(relative_path, root_key)
    model = parse(content)

    assert isinstance(model, model_class)
    if model_class is GemsSystem:
        # Area ids are lowercased, as Antares Simulator does
        for connection in content["area-connections"]:
            connection["area"] = connection["area"].lower()
    assert serialize(model, exclude_unset=True) == content


@pytest.mark.parametrize("model_class, parse, serialize, relative_path, root_key", GEMS_FILES)
def test_api_uses_camel_case(
    model_class: type[GemsBaseModel],
    parse: Callable[[Any], GemsBaseModel],
    serialize: Callable[..., dict[str, Any]],
    relative_path: str,
    root_key: str | None,
) -> None:
    model = parse(_read_gems_file(relative_path, root_key))
    dumped = model.model_dump(mode="json", by_alias=True)

    assert {key for key in _all_keys(dumped) if "-" in key or "_" in key} == set()
    assert model_class.model_validate(dumped) == model


def test_system_aliases() -> None:
    system = parse_gems_system(_read_gems_file("system/system.yml", "system"))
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
    taxonomy = parse_gems_taxonomy(content)

    assert taxonomy.categories[0].parent_category == "root"
    assert taxonomy.categories[0].variables == [{"my-key": 1, "my_key": 2}]
    assert serialize_gems_taxonomy(taxonomy, exclude_unset=True) == content


def test_unknown_system_keys_are_kept_as_is() -> None:
    content = {"id": "system", "components": [], "my-extra-key": {"nested-key": 1}}
    system = parse_gems_system(content)

    assert serialize_gems_system(system, exclude_unset=True) == content


def test_unknown_keys_are_validated_by_the_gems_models() -> None:
    content = _read_gems_file("catalogs/antares_legacy_area_catalog.yml", "catalog")
    content["my-extra-key"] = 1

    # The file data keep the unknown keys: the catalog model forbids them
    with pytest.raises(ValidationError, match="my-extra-key"):
        parse_gems_catalog(content)


def test_kebab_case_is_only_accepted_in_files() -> None:
    content = {"id": "component", "model": "library.model", "scenario-group": "sg1"}
    system = parse_gems_system({"id": "system", "components": [content]})
    assert system.components[0].scenario_group == "sg1"

    # The models themselves only know the camelCase aliases
    with pytest.raises(ValidationError, match="scenario-group"):
        GemsComponent.model_validate(content)


def test_file_errors_refer_to_the_file_keys() -> None:
    component = {"id": "component", "model": "library.model", "integer-strategy": {"id": "unknown"}}
    with pytest.raises(ValidationError, match=r"components\.0\.integer-strategy\.id"):
        parse_gems_system({"id": "system", "components": [component]})

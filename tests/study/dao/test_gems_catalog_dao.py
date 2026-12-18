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

import pytest
from pydantic import ValidationError

from antarest.core.exceptions import GemsCatalogAlreadyExists
from antarest.study.business.model.gems.catalog import GemsCatalog
from antarest.study.dao.api.study_dao import ReadOnlyAdapter, StudyDao
from antarest.study.dao.file.file_study_gems_serialization import dump_gems_file, parse_gems_file
from antarest.study.storage.rawstudy.model.filesystem.yaml_file_node import YAMLReader
from tests.study.dao.conftest import assert_catalogs_equal, prepare_catalog_taxonomy

ASSET = Path(__file__).parent / "assets/gems/catalogs/antares_legacy_area_catalog.yml"


def test_catalogs_roundtrip(dao_10_2: StudyDao, gems_catalog: GemsCatalog) -> None:
    prepare_catalog_taxonomy(dao_10_2)
    assert dao_10_2.get_catalogs() == []
    # The fixture comes from AntaresLegacyModels-to-GEMS-Converter.
    expected = YAMLReader().read(ASSET)["catalog"]
    dao_10_2.save_catalogs([gems_catalog])
    saved = dao_10_2.get_catalogs()
    assert len(saved) == 1
    actual = dump_gems_file(saved[0], exclude_unset=True)
    actual["metrics-definition"].sort(key=lambda metric: metric["id"])
    expected["metrics-definition"].sort(key=lambda metric: metric["id"])
    assert actual == expected
    assert ReadOnlyAdapter(dao_10_2).get_catalogs() == saved

    other = gems_catalog.model_copy(update={"id": "another_catalog"})
    dao_10_2.save_catalogs([other])
    assert_catalogs_equal(dao_10_2.get_catalogs(), [other, gems_catalog])

    with pytest.raises(GemsCatalogAlreadyExists):
        dao_10_2.save_catalogs([gems_catalog.model_copy(update={"taxonomy": "another_taxonomy"})])
    assert_catalogs_equal(dao_10_2.get_catalogs(), [other, gems_catalog])


def test_duplicate_metric_ids_are_rejected() -> None:
    content = YAMLReader().read(ASSET)["catalog"]
    # A different definition with the same ID would make view references ambiguous.
    content["metrics-definition"][1]["id"] = content["metrics-definition"][0]["id"]
    with pytest.raises(ValidationError, match="Duplicate metric IDs in catalog: OV.COST"):
        parse_gems_file(GemsCatalog, content)


@pytest.mark.parametrize("field, alias", [("terms-operator", "termsOperator"), ("time-operator", "timeOperator")])
def test_invalid_operator(field: str, alias: str) -> None:
    content = YAMLReader().read(ASSET)["catalog"]
    content["metrics-definition"][0][field] = "unsupported"
    # The errors refer to the fields by their API alias
    with pytest.raises(ValidationError, match=alias):
        parse_gems_file(GemsCatalog, content)


@pytest.mark.parametrize("catalog_id", ["../outside", "/absolute", "", "with/slash"])
def test_invalid_catalog_id(catalog_id: str) -> None:
    content = YAMLReader().read(ASSET)["catalog"]
    content["id"] = catalog_id
    with pytest.raises(ValidationError):
        parse_gems_file(GemsCatalog, content)


def test_catalog_batch_rejects_duplicates_before_writing(dao_10_2: StudyDao, gems_catalog: GemsCatalog) -> None:
    prepare_catalog_taxonomy(dao_10_2)
    with pytest.raises(GemsCatalogAlreadyExists):
        dao_10_2.save_catalogs([gems_catalog, gems_catalog])
    assert dao_10_2.get_catalogs() == []

    dao_10_2.save_catalogs([gems_catalog])
    with pytest.raises(GemsCatalogAlreadyExists):
        dao_10_2.save_catalogs([gems_catalog])
    assert_catalogs_equal(dao_10_2.get_catalogs(), [gems_catalog])

    dao_10_2.save_catalogs([])
    assert_catalogs_equal(dao_10_2.get_catalogs(), [gems_catalog])
    new_catalog = gems_catalog.model_copy(update={"id": "another_catalog"})
    dao_10_2.save_catalogs([new_catalog])
    assert_catalogs_equal(dao_10_2.get_catalogs(), [new_catalog, gems_catalog])


def test_catalog_batch_preserves_metric_fields(dao_10_2: StudyDao) -> None:
    prepare_catalog_taxonomy(dao_10_2)
    content = {
        "id": "catalog",
        "taxonomy": "antares_legacy_taxonomy",
        "location": {"taxonomyCategory": "balance"},
        "metricsDefinition": [
            {"id": "z", "termsOperator": "sum", "timeOperator": "avg"},
            {
                "id": "a",
                "termsOperator": "avg",
                "timeOperator": "sum",
                "terms": [],
                "breakdown": None,
                "filter": None,
            },
            {
                "id": "m",
                "termsOperator": "sum",
                "timeOperator": "sum",
                "terms": [
                    {"taxonomyCategory": "balance", "outputId": "price"},
                    {"taxonomyCategory": "balance", "outputId": "cost", "locationPort": None},
                ],
                "breakdown": [],
            },
        ],
    }
    catalog = GemsCatalog.model_validate(content)
    empty_catalog = catalog.model_copy(update={"id": "empty_catalog", "metrics_definition": []})
    dao_10_2.save_catalogs([empty_catalog, catalog])
    saved = dao_10_2.get_catalogs()
    assert_catalogs_equal(saved, [catalog, empty_catalog])
    actual_catalog_with_metrics = saved[0].model_dump(mode="json", by_alias=True, exclude_unset=True)
    actual_catalog_with_metrics["metricsDefinition"].sort(key=lambda metric: metric["id"])
    expected_metrics = content["metricsDefinition"]
    assert isinstance(expected_metrics, list)
    expected_metrics.sort(key=lambda metric: metric["id"])
    assert actual_catalog_with_metrics == content

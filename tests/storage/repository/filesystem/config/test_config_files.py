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

import logging
import shutil
import textwrap
import typing as t
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import pytest
from antares.study.version import StudyVersion

from antarest.core.exceptions import InvalidFieldForVersionError
from antarest.core.serde.ini_writer import write_ini_file
from antarest.output.model.output_type import OutputType
from antarest.study.business.model.binding_constraint_model import (
    BindingConstraint,
    BindingConstraintFrequency,
    ClusterTerm,
    ConstraintTerm,
    LinkTerm,
)
from antarest.study.business.model.common import FilterOption
from antarest.study.business.model.config.general_model import Mode
from antarest.study.business.model.district_model import District
from antarest.study.business.model.renewable_cluster_model import RenewableCluster
from antarest.study.business.model.sts_model import (
    AdditionalConstraintOperator,
    AdditionalConstraintVariable,
    Occurrence,
    STStorage,
    STStorageAdditionalConstraint,
    STStorageGroup,
)
from antarest.study.business.model.thermal_cluster_model import (
    ThermalCluster,
    ThermalClusterGroup,
    ThermalCostGeneration,
)
from antarest.study.model import (
    STUDY_VERSION_8_8,
    STUDY_VERSION_9_2,
    STUDY_VERSION_10_2,
    STUDY_VERSION_10_3,
)
from antarest.study.storage.rawstudy.model.filesystem.config.files import (
    _parse_bindings,
    _parse_links_filtering,
    _parse_renewables,
    _parse_sets,
    _parse_st_storage,
    _parse_st_storage_additional_constraints,
    _parse_thermal,
    build,
    parse_area,
    parse_outputs,
    parse_simulation,
    parse_simulation_zip,
)
from antarest.study.storage.rawstudy.model.filesystem.config.model import (
    AreaConfig,
    BindingConstraintConfig,
    FileStudyTreeConfig,
    LinkConfig,
    Simulation,
)
from antarest.study.storage.rawstudy.model.filesystem.config.thermal import (
    parse_thermal_cluster,
    serialize_thermal_cluster,
)
from antarest.study.storage.rawstudy.model.filesystem.factory import FileStudy
from tests.storage.business.assets import ASSETS_DIR


@pytest.fixture(name="study_path")
def study_path_fixture(tmp_path: Path) -> Path:
    """
    Create a study directory with the minimal structure required to build the configuration.
    """
    study_path = tmp_path / "my-study"
    (study_path / "input/bindingconstraints/").mkdir(parents=True)
    (study_path / "input/bindingconstraints/bindingconstraints.ini").touch()

    (study_path / "input/areas").mkdir(parents=True)
    (study_path / "input/areas/list.txt").touch()
    (study_path / "input/areas/sets.ini").touch()

    (study_path / "input/links").mkdir(parents=True)
    (study_path / "input/thermal/clusters").mkdir(parents=True)

    (study_path / "settings").mkdir(parents=True)
    (study_path / "settings/generaldata.ini").touch()

    return study_path


def test_parse_output_parameters(study_path: Path) -> None:
    content = """
    [output]
    synthesis = true
    storenewset = true
    archives =
    """
    (study_path / "settings/generaldata.ini").write_text(content)

    config = FileStudyTreeConfig(
        study_path=study_path,
        path=study_path,
        version=StudyVersion.parse("0"),
        store_new_set=True,
        study_id="id",
        output_path=study_path / "output",
    )
    assert build(study_path, "id") == config


def test_parse_bindings(study_path: Path) -> None:
    # Setup files
    content = """\
    [bindA]
    id = bindA
    name = bindA
    filter-synthesis = hourly
    area_1%area_2 = 4
    area_3.thermal_1 = 5.3%2
    
    [bindB]
    id = bindB
    name = bindB
    type = weekly
    group = My Group
    filter-year-by-year = weekly, annual
    """
    (study_path / "input/bindingconstraints/bindingconstraints.ini").write_text(textwrap.dedent(content))
    study_path.joinpath("study.antares").write_text("[antares] \n version = 870")

    actual = _parse_bindings(study_path)
    expected = [
        BindingConstraint.model_validate(
            {
                "name": "bindA",
                "time_step": BindingConstraintFrequency.HOURLY,
                "group": "default",
                "filter_synthesis": [FilterOption.HOURLY],
                "filter_year_by_year": [],
                "terms": [
                    ConstraintTerm(weight=4.0, offset=None, data=LinkTerm(area1="area_1", area2="area_2")),
                    ConstraintTerm(weight=5.3, offset=2, data=ClusterTerm(area="area_3", cluster="thermal_1")),
                ],
            }
        ),
        BindingConstraint.model_validate(
            {
                "name": "bindB",
                "time_step": BindingConstraintFrequency.WEEKLY,
                "group": "My Group",
                "filter_synthesis": [],
                "filter_year_by_year": [FilterOption.WEEKLY, FilterOption.ANNUAL],
            }
        ),
    ]
    assert actual == expected


def test_parse_outputs(study_path: Path) -> None:
    output_path = study_path / "output/20201220-1456eco-hello/"
    output_path.mkdir(parents=True)

    (output_path / "about-the-study").mkdir()
    file = output_path / "about-the-study/parameters.ini"
    content = """\
    [general]
    nbyears = 1
    year-by-year = true
    user-playlist = true
    
    [output]
    synthesis = true
    
    [playlist]
    playlist_year + = 0
    """
    file.write_text(textwrap.dedent(content))

    (output_path / "checkIntegrity.txt").touch()

    config = FileStudyTreeConfig(
        study_path=study_path,
        path=study_path,
        study_id="id",
        version=StudyVersion.parse("0"),
        output_path=study_path / "output",
        outputs={
            "20201220-1456eco-hello": Simulation(
                name="hello",
                date="20201220-1456",
                mode=Mode.ECONOMY,
                nbyears=1,
                synthesis=True,
                by_year=True,
                error=False,
                playlist=[1],
                xpansion="",
                output_type=OutputType.LEGACY,
            )
        },
    )
    assert build(study_path, "id") == config


@pytest.mark.parametrize(
    "assets_name, expected",
    [
        (
            "test_output_zip_not_zipped.zip",
            {
                "20230127-1550eco": Simulation(
                    name="",
                    date="20230127-1550",
                    mode=Mode.ECONOMY,
                    nbyears=1,
                    synthesis=True,
                    by_year=False,
                    error=False,
                    playlist=[],
                    archived=False,
                    xpansion="",
                    output_type=OutputType.LEGACY,
                ),
                "20230203-1530eco": Simulation(
                    name="",
                    date="20230203-1530",
                    mode=Mode.ECONOMY,
                    nbyears=1,
                    synthesis=False,
                    by_year=False,
                    error=False,
                    playlist=[],
                    archived=False,
                    xpansion="1.0.2",
                    output_type=OutputType.LEGACY,
                ),
                "20230203-1531eco": Simulation(
                    name="",
                    date="20230203-1531",
                    mode=Mode.ECONOMY,
                    nbyears=1,
                    synthesis=False,
                    by_year=False,
                    error=False,
                    playlist=[],
                    archived=True,
                    xpansion="",
                    output_type=OutputType.LEGACY,
                ),
                "20230203-1600eco": Simulation(
                    name="",
                    date="20230203-1600",
                    mode=Mode.ECONOMY,
                    nbyears=1,
                    synthesis=True,
                    by_year=False,
                    error=True,
                    playlist=[],
                    archived=False,
                    xpansion="",
                    output_type=OutputType.LEGACY,
                ),
            },
        ),
    ],
)
def test_parse_outputs__nominal(tmp_path: Path, assets_name: str, expected: t.Dict[str, t.Any]) -> None:
    """
    This test decompresses a zipped study (stored in the `assets` directory)
    into a temporary directory and executes the parsing of the outputs.
    The result of the analysis is checked to match the expected output data.
    """
    pkg_dir = ASSETS_DIR.joinpath(assets_name)
    with ZipFile(pkg_dir) as zf:
        zf.extractall(tmp_path)
    output_path = tmp_path.joinpath("output")
    actual = parse_outputs(output_path)
    assert actual == expected


def test_parse_sets(study_path: Path) -> None:
    content = """\
    [hello]
    output = true
    + = a
    + = b
    """
    (study_path / "input/areas/sets.ini").write_text(textwrap.dedent(content))

    assert _parse_sets(study_path) == {
        "hello": District(id="hello", name="hello", add_areas=["a", "b"], output=True, apply_filter="remove-all")
    }

    content = """\
    [hello]
    output = true
    apply-filter = add-all
    - = a
    - = b
    """
    (study_path / "input/areas/sets.ini").write_text(textwrap.dedent(content))

    assert _parse_sets(study_path) == {
        "hello": District(id="hello", name="hello", subtract_areas=["a", "b"], output=True, apply_filter="add-all")
    }

    content = """\
    [hello]
    output = false
    apply-filter = add-all
    - = a
    - = b
    + = c
    """
    (study_path / "input/areas/sets.ini").write_text(textwrap.dedent(content))

    assert _parse_sets(study_path) == {
        "hello": District(
            id="hello", name="hello", subtract_areas=["a", "b"], add_areas=["c"], output=False, apply_filter="add-all"
        )
    }


def test_parse_area(study_path: Path) -> None:
    (study_path / "input/areas/list.txt").write_text("FR\n")
    (study_path / "input/areas/fr").mkdir(parents=True)
    content = """
    [filtering]
    filter-synthesis = daily, monthly
    filter-year-by-year = hourly, weekly, annual
    """
    (study_path / "input/areas/fr/optimization.ini").write_text(content)

    config = FileStudyTreeConfig(
        study_path=study_path,
        path=study_path,
        study_id="id",
        version=StudyVersion.parse("0"),
        output_path=study_path / "output",
        areas={
            "fr": AreaConfig(
                name="FR",
                thermals=[],
                renewables=[],
                links={},
                filters_year=["hourly", "weekly", "annual"],
                filters_synthesis=["daily", "monthly"],
            )
        },
    )
    assert build(study_path, "id") == config


def test_parse_area__extra_area(study_path: Path) -> None:
    """
    Test the case where an extra area is present in the `list.txt` file.

    The extra area should be taken into account with default values to avoid any parsing error.
    """

    (study_path / "input/areas/list.txt").write_text("FR\nDE\n")
    (study_path / "input/areas/fr").mkdir(parents=True)
    content = """
    [filtering]
    filter-synthesis = daily, monthly
    filter-year-by-year = hourly, weekly, annual
    """
    (study_path / "input/areas/fr/optimization.ini").write_text(content)

    all_filters = ["hourly", "daily", "weekly", "monthly", "annual"]
    config = FileStudyTreeConfig(
        study_path=study_path,
        path=study_path,
        study_id="id",
        version=StudyVersion.parse("0"),
        output_path=study_path / "output",
        areas={
            "fr": AreaConfig(
                name="FR",
                thermals=[],
                renewables=[],
                links={},
                filters_year=["hourly", "weekly", "annual"],
                filters_synthesis=["daily", "monthly"],
            ),
            "de": AreaConfig(
                name="DE",
                links={},
                thermals=[],
                renewables=[],
                # No optimization.ini → simulator default = all filters enabled.
                filters_synthesis=all_filters,
                filters_year=all_filters,
                st_storages=[],
            ),
        },
    )
    assert build(study_path, "id") == config


_ALL_FILTERS = ["hourly", "daily", "weekly", "monthly", "annual"]


def test_parse_area_no_optimization_ini_defaults_to_all_filters(study_path: Path) -> None:
    """Area folder exists but no optimization.ini → both filters default to all 5
    (simulator convention: absent = all frequencies enabled)."""
    (study_path / "input/areas/fr").mkdir(parents=True)

    area = parse_area(study_path, "FR")
    assert area.filters_synthesis == _ALL_FILTERS
    assert area.filters_year == _ALL_FILTERS


def test_parse_area_optimization_ini_missing_filtering_section(study_path: Path) -> None:
    """optimization.ini exists but lacks [filtering] section → both filters default to all 5."""
    (study_path / "input/areas/fr").mkdir(parents=True)
    (study_path / "input/areas/fr/optimization.ini").write_text("[nodal optimization]\nnon-dispatchable-power = true\n")

    area = parse_area(study_path, "FR")
    assert area.filters_synthesis == _ALL_FILTERS
    assert area.filters_year == _ALL_FILTERS


def test_parse_area_only_one_filter_key_present(study_path: Path) -> None:
    """[filtering] has one key but not the other → present one parsed, missing one defaults to all 5."""
    (study_path / "input/areas/fr").mkdir(parents=True)
    content = """
    [filtering]
    filter-synthesis = daily, monthly
    """
    (study_path / "input/areas/fr/optimization.ini").write_text(content)

    area = parse_area(study_path, "FR")
    assert area.filters_synthesis == ["daily", "monthly"]
    assert area.filters_year == _ALL_FILTERS


def test_parse_area_explicit_empty_filter_preserved(study_path: Path) -> None:
    """`filter-synthesis = ` (key present, no value) is preserved as `[]` — user intent
    distinct from "key absent" which defaults to all filters."""
    (study_path / "input/areas/fr").mkdir(parents=True)
    content = """
    [filtering]
    filter-synthesis =
    filter-year-by-year = annual
    """
    (study_path / "input/areas/fr/optimization.ini").write_text(content)

    area = parse_area(study_path, "FR")
    assert area.filters_synthesis == []
    assert area.filters_year == ["annual"]


def test_parse_area_filters_normalized_to_canonical_order(study_path: Path) -> None:
    """Comma-separated filters are normalized to canonical (HOURLY → ANNUAL) order
    regardless of input order, and lowercased."""
    (study_path / "input/areas/fr").mkdir(parents=True)
    content = """
    [filtering]
    filter-synthesis = ANNUAL, HOURLY, monthly
    filter-year-by-year = weekly
    """
    (study_path / "input/areas/fr/optimization.ini").write_text(content)

    area = parse_area(study_path, "FR")
    assert area.filters_synthesis == ["hourly", "monthly", "annual"]
    assert area.filters_year == ["weekly"]


# noinspection SpellCheckingInspection
THERMAL_LIST_INI = """\
[t1]
name = t1

[t2]
name = UPPER2
enabled = false

[UPPER3]
name = UPPER3
enabled = true
nominalcapacity = 456.5
"""


def test_parse_thermal(study_path: Path) -> None:
    study_path.joinpath("study.antares").write_text("[antares] \n version = 700")
    ini_path = study_path.joinpath("input/thermal/clusters/fr/list.ini")

    # Error case: `input/thermal/clusters/fr` directory is missing.
    assert not ini_path.parent.exists()
    actual = _parse_thermal(study_path, "fr")
    assert actual == []

    # Error case: `list.ini` is missing.
    ini_path.parent.mkdir(parents=True)
    actual = _parse_thermal(study_path, "fr")
    assert actual == []

    # Nominal case: `list.ini` is found.
    ini_path.write_text(THERMAL_LIST_INI)
    actual = _parse_thermal(study_path, "fr")
    expected = [
        ThermalCluster(id="t1", name="t1", enabled=True),
        ThermalCluster(id="UPPER2", name="UPPER2", enabled=False),
        ThermalCluster(id="UPPER3", name="UPPER3", enabled=True, nominal_capacity=456.5),
    ]
    assert actual == expected


# noinspection SpellCheckingInspection
THERMAL_860_LIST_INI = """\
[t1]
name = t1

[t2]
name = t2
co2 = 156
nh3 = 456
"""


@pytest.mark.parametrize("version", [850, 860, 870])
def test_parse_thermal_860(study_path: Path, version: int, caplog: Any) -> None:
    study_path.joinpath("study.antares").write_text(f"[antares] \n version = {version}")
    ini_path = study_path.joinpath("input/thermal/clusters/fr/list.ini")
    ini_path.parent.mkdir(parents=True)
    ini_path.write_text(THERMAL_860_LIST_INI)
    with caplog.at_level(logging.WARNING):
        actual = _parse_thermal(study_path, "fr")
    if version == 860:
        expected = [
            ThermalCluster(
                id="t1",
                name="t1",
                co2=0,
                nh3=0,
                so2=0,
                nox=0,
                pm2_5=0,
                pm5=0,
                pm10=0,
                nmvoc=0,
                op1=0,
                op2=0,
                op3=0,
                op4=0,
                op5=0,
            ),
            ThermalCluster(
                id="t2",
                name="t2",
                co2=156,
                nh3=456,
                so2=0,
                nox=0,
                pm2_5=0,
                pm5=0,
                pm10=0,
                nmvoc=0,
                op1=0,
                op2=0,
                op3=0,
                op4=0,
                op5=0,
            ),
        ]
        assert not caplog.text
    elif version == 870:
        expected = [
            ThermalCluster(
                id="t1",
                name="t1",
                co2=0,
                nh3=0,
                so2=0,
                nox=0,
                pm2_5=0,
                pm5=0,
                pm10=0,
                nmvoc=0,
                op1=0,
                op2=0,
                op3=0,
                op4=0,
                op5=0,
                cost_generation=ThermalCostGeneration.SET_MANUALLY,
                efficiency=100,
                variable_o_m_cost=0,
            ),
            ThermalCluster(
                id="t2",
                name="t2",
                co2=156,
                nh3=456,
                so2=0,
                nox=0,
                pm2_5=0,
                pm5=0,
                pm10=0,
                nmvoc=0,
                op1=0,
                op2=0,
                op3=0,
                op4=0,
                op5=0,
                cost_generation=ThermalCostGeneration.SET_MANUALLY,
                efficiency=100,
                variable_o_m_cost=0,
            ),
        ]
        assert not caplog.text
    else:
        expected = [ThermalCluster(id="t1", name="t1")]
        assert "Field nh3 is not a valid field for study version 8.5" in caplog.text
    assert actual == expected


# noinspection SpellCheckingInspection
REWABLES_LIST_INI = """\
[t1]
name = t1

[t2]
name = UPPER2
enabled = false

[UPPER3]
name = UPPER3
enabled = true
nominalcapacity = 456.5
"""


def test_parse_renewables(study_path: Path) -> None:
    study_path.joinpath("study.antares").write_text("[antares] \n version = 810")
    ini_path = study_path.joinpath("input/renewables/clusters/fr/list.ini")

    # Error case: `input/renewables/clusters/fr` directory is missing.
    assert not ini_path.parent.exists()
    actual = _parse_renewables(study_path, "fr")
    assert actual == []

    # Error case: `list.ini` is missing.
    ini_path.parent.mkdir(parents=True)
    actual = _parse_renewables(study_path, "fr")
    assert actual == []

    # Nominal case: `list.ini` is found.
    ini_path.write_text(REWABLES_LIST_INI)
    actual = _parse_renewables(study_path, "fr")
    expected = [
        RenewableCluster(id="t1", name="t1", enabled=True),
        RenewableCluster(id="UPPER2", name="UPPER2", enabled=False),
        RenewableCluster(id="UPPER3", name="UPPER3", enabled=True, nominal_capacity=456.5),
    ]
    assert actual == expected


# noinspection SpellCheckingInspection
ST_STORAGE_LIST_INI = """\
[siemens battery]
name = Siemens Battery
group = Battery
injectionnominalcapacity = 150.0
withdrawalnominalcapacity = 150.0
reservoircapacity = 600.0
efficiency = 0.94
initiallevel = 0
initialleveloptim = True

[grand maison]
name = Grand'Maison
group = PSP_closed
injectionnominalcapacity = 1500.0
withdrawalnominalcapacity = 1800.0
reservoircapacity = 20000.0
efficiency = 0.78
initiallevel = 0.91
initialleveloptim = False
"""


def test_parse_st_storage(study_path: Path) -> None:
    study_path.joinpath("study.antares").write_text("[antares] \n version = 860")
    config_dir = study_path.joinpath("input", "st-storage", "clusters", "fr")
    config_dir.mkdir(parents=True)
    config_dir.joinpath("list.ini").write_text(ST_STORAGE_LIST_INI)
    # noinspection SpellCheckingInspection
    assert _parse_st_storage(study_path, "fr") == [
        STStorage(
            id="siemens battery",
            name="Siemens Battery",
            group=STStorageGroup.BATTERY,
            injection_nominal_capacity=150.0,
            withdrawal_nominal_capacity=150.0,
            reservoir_capacity=600.0,
            efficiency=0.94,
            initial_level=0.0,
            initial_level_optim=True,
        ),
        STStorage(
            id="grand maison",
            name="Grand'Maison",
            group=STStorageGroup.PSP_CLOSED,
            injection_nominal_capacity=1500.0,
            withdrawal_nominal_capacity=1800.0,
            reservoir_capacity=20000.0,
            efficiency=0.78,
            initial_level=0.91,
            initial_level_optim=False,
        ),
    ]

    # With a study version anterior to 860, it should always return an empty list
    study_path.joinpath("study.antares").write_text("[antares] \n version = 850")
    assert _parse_st_storage(study_path, "fr") == []


def test_parse_st_storage_with_no_file(tmp_path: Path) -> None:
    assert _parse_st_storage(tmp_path, "") == []


ADDITIONAL_CONSTRAINTS_INI = """\
[Withdrawal-1]
variable = withdrawal
operator = equal
hours = [1,3,5], [120,121,122,123,124,125,126,127,128]

[nettinG?-1]
variable = netting
operator = less
hours = [1, 168]
"""


def test_parse_st_storage_additional_constraints(study_path: Path) -> None:
    # Set up
    study_path.joinpath("study.antares").write_text("[antares] \n version = 9.2")
    config_dir = study_path.joinpath("input", "st-storage", "constraints", "fr", "sts_test")
    config_dir.mkdir(parents=True)
    config_dir.joinpath("additional-constraints.ini").write_text(ADDITIONAL_CONSTRAINTS_INI)

    storage = STStorage.model_validate({"name": "sts_test"})
    storage2 = STStorage.model_validate({"name": "sts_test_2"})
    # Check values
    assert _parse_st_storage_additional_constraints(study_path, "fr", [storage, storage2]) == {
        "sts_test": [
            STStorageAdditionalConstraint(
                id="withdrawal-1",
                name="Withdrawal-1",
                variable=AdditionalConstraintVariable.WITHDRAWAL,
                operator=AdditionalConstraintOperator.EQUAL,
                occurrences=[
                    Occurrence(hours=[1, 3, 5]),
                    Occurrence(hours=[120, 121, 122, 123, 124, 125, 126, 127, 128]),
                ],
                enabled=True,
            ),
            STStorageAdditionalConstraint(
                id="netting -1",
                name="nettinG?-1",
                variable=AdditionalConstraintVariable.NETTING,
                operator=AdditionalConstraintOperator.LESS,
                occurrences=[Occurrence(hours=[1, 168])],
                enabled=True,
            ),
        ],
        "sts_test_2": [],
    }

    # With a study version anterior to 9.2, it should always return an empty list
    study_path.joinpath("study.antares").write_text("[antares] \n version = 880")
    assert _parse_st_storage_additional_constraints(study_path, "fr", [storage]) == {}


def test_parse_st_storage_additional_constraints_no_file(study_path: Path) -> None:
    """
    The file is optional, and if not present, we should return an empty list.
    """
    # Set up
    study_path.joinpath("study.antares").write_text("[antares] \n version = 9.2")
    config_dir = study_path.joinpath("input", "st-storage", "constraints")
    config_dir.mkdir(parents=True)

    # Check values
    assert _parse_st_storage_additional_constraints(study_path, "fr", []) == {}


def test_parse_links(study_path: Path) -> None:
    (study_path / "input/links/fr").mkdir(parents=True)
    content = """
    [l1]
    filter-synthesis = annual
    filter-year-by-year = hourly
    """
    (study_path / "input/links/fr/properties.ini").write_text(content)

    link = LinkConfig(filters_synthesis=["annual"], filters_year=["hourly"])
    assert _parse_links_filtering(study_path, "fr") == {"l1": link}


def test_parse_links_multiple_filters(study_path: Path) -> None:
    (study_path / "input/links/fr").mkdir(parents=True)
    content = """
    [l1]
    filter-synthesis = hourly, daily, weekly
    filter-year-by-year = monthly, annual
    """
    (study_path / "input/links/fr/properties.ini").write_text(content)

    result = _parse_links_filtering(study_path, "fr")
    assert set(result["l1"].filters_synthesis) == {"hourly", "daily", "weekly"}
    assert set(result["l1"].filters_year) == {"monthly", "annual"}


def test_parse_links_missing_filter_keys_default_to_all_filters(study_path: Path) -> None:
    (study_path / "input/links/fr").mkdir(parents=True)
    (study_path / "input/links/fr/properties.ini").write_text("[l1]\nhurdles-cost = true\n")

    result = _parse_links_filtering(study_path, "fr")
    all_filters = {"hourly", "daily", "weekly", "monthly", "annual"}
    assert set(result["l1"].filters_synthesis) == all_filters
    assert set(result["l1"].filters_year) == all_filters


def test_parse_links_multiple_destinations(study_path: Path) -> None:
    (study_path / "input/links/fr").mkdir(parents=True)
    content = """
    [de]
    filter-synthesis = annual

    [be]
    filter-year-by-year = hourly
    """
    (study_path / "input/links/fr/properties.ini").write_text(content)

    result = _parse_links_filtering(study_path, "fr")
    all_filters = {"hourly", "daily", "weekly", "monthly", "annual"}
    assert result["de"].filters_synthesis == ["annual"]
    assert set(result["de"].filters_year) == all_filters
    assert set(result["be"].filters_synthesis) == all_filters
    assert result["be"].filters_year == ["hourly"]


def test_parse_links_whitespace_tolerance(study_path: Path) -> None:
    (study_path / "input/links/fr").mkdir(parents=True)
    content = """
    [l1]
    filter-synthesis =   hourly  ,  daily
    filter-year-by-year = annual
    """
    (study_path / "input/links/fr/properties.ini").write_text(content)

    result = _parse_links_filtering(study_path, "fr")
    assert set(result["l1"].filters_synthesis) == {"hourly", "daily"}
    assert result["l1"].filters_year == ["annual"]


def test_link_to_config_round_trip() -> None:
    from antarest.study.business.model.common import FilterOption
    from antarest.study.business.model.link_model import Link

    link = Link(
        area1="de",
        area2="fr",
        filter_synthesis=[FilterOption.HOURLY, FilterOption.DAILY],
        filter_year_by_year=[FilterOption.ANNUAL],
    )

    config = link.to_config()
    assert config.filters_synthesis == ["hourly", "daily"]
    assert config.filters_year == ["annual"]


def _set_up_output(study_path: Path, output_id: str) -> None:
    output_path = study_path / "output"
    output = output_path / output_id
    output.mkdir(parents=True)

    ini_path = output / "about-the-study" / "parameters.ini"
    ini_path.parent.mkdir(parents=True)

    write_ini_file(ini_path, {"general": {"nbyears": "1", "year-by-year": False}, "output": {"synthesis": True}})


def test_parse_simulation(empty_study_880: FileStudy) -> None:
    """
    Ensures we're able to parse a simulation
    """
    output_id = "20250521-1009eco-fake_output"
    study_path = empty_study_880.config.path
    _set_up_output(study_path, output_id)

    output = study_path / "output" / output_id
    for file in [
        "file_1.txt",
        "file_2.txt",
        "file_3.mps",
        "checkIntegrity.txt",
        # Other extensions that we should support
        "file_4.ini",
        "file_5.yml",
        "file_6.yaml",
        "file_7.csv",
        "file_8.log",
    ]:
        (output / file).touch()

    # Create a `views` folder with its sub-folders to ensure we see them in the output tree
    views_folder = output / "views"
    (views_folder / "input").mkdir(parents=True)
    (views_folder / "output").mkdir()
    for file in ["view_config.yml", "system-for-views.yml"]:
        (views_folder / "input" / file).touch()
    (views_folder / "output" / "view_area--hourly--20261104T153938.parquet").touch()

    # Also create an `economy` folder to ensure we see it
    (output / "economy").mkdir()

    simulation = parse_simulation(output, output_id)

    # Check the simulation object
    assert not simulation.error
    assert simulation.mode == Mode.ECONOMY
    assert simulation.date == "20250521-1009"

    # Check the FileStudyTree object
    # Ensures we see the same tree no matter the simulation `error` attribute.
    for status in [True, False]:
        simulation.error = status
        empty_study_880.config.outputs = {output_id: simulation}
        tree = empty_study_880.tree.build()
        output_tree = tree["output"].get()
        assert len(output_tree.keys()) == 1
        # Asserts every .txt file is scanned but not the .mps one
        assert "file_1" in output_tree[output_id]
        assert "file_2" in output_tree[output_id]
        assert "checkIntegrity" in output_tree[output_id]
        assert "file_3" not in output_tree[output_id]
        assert "file_4" in output_tree[output_id]
        assert "file_5" in output_tree[output_id]
        assert "file_6" in output_tree[output_id]
        assert "file_7" in output_tree[output_id]
        assert "file_8" in output_tree[output_id]
        # Asserts the `economy` folder is scanned
        assert "economy" in output_tree[output_id]
        assert "adequacy" not in output_tree[output_id]
        # Asserts the GEMS folder and its sub-folders are scanned
        views_tree = output_tree[output_id]["views"]
        assert set(views_tree) == {"input", "output"}
        assert set(views_tree["input"]) == {"view_config", "system-for-views"}
        assert set(views_tree["output"]) == {"view_area--hourly--20261104T153938"}


def test_parse_simulation_error_parameter(empty_study_880: FileStudy) -> None:
    output_id = "20250521-1009eco-fake_output"
    study_path = empty_study_880.config.path
    _set_up_output(study_path, output_id)

    output_path = study_path / "output" / output_id

    # 1st case: no `checkIntegrity.txt`, no `execution_info.ini` -> Simulation in error
    simulation = parse_simulation(output_path, output_id)
    assert simulation.error is True

    # 2nd case: add a `checkIntegrity.txt` file -> Simulation succeeded
    (output_path / "checkIntegrity.txt").touch()
    simulation = parse_simulation(output_path, output_id)
    assert not simulation.error

    # 3rd case: Only a `execution_info.ini` file -> Simulation succeeded
    (output_path / "checkIntegrity.txt").unlink()
    (output_path / "execution_info.ini").touch()
    simulation = parse_simulation(output_path, output_id)
    assert not simulation.error


def test_parse_simulation_output_type(empty_study_880: FileStudy) -> None:
    output_id = "20250521-1009eco-fake_output"
    study_path = empty_study_880.config.path
    _set_up_output(study_path, output_id)

    output_folder = study_path / "output"
    output_path = output_folder / output_id

    # Creates ZIP to test it too
    zipped_id = "20250522-1009eco"
    shutil.make_archive(str(output_folder / zipped_id), "zip", root_dir=output_folder / output_id)
    output_archived_path = output_folder / f"{zipped_id}.zip"

    # 1st case: No `views` folder -> Should be seen as Legacy
    simulation = parse_simulation(output_path, output_id)
    assert simulation.output_type == OutputType.LEGACY

    simulation = parse_simulation_zip(output_archived_path)
    assert simulation.output_type == OutputType.LEGACY

    # 2nd case: A root file whose name starts with `views` -> Should still be seen as Legacy
    (output_path / "views-summary.txt").touch()
    simulation = parse_simulation(output_path, output_id)
    assert simulation.output_type == OutputType.LEGACY

    output_archived_path.unlink()
    shutil.make_archive(str(output_folder / zipped_id), "zip", root_dir=output_folder / output_id)
    simulation = parse_simulation_zip(output_archived_path)
    assert simulation.output_type == OutputType.LEGACY

    # 3rd case: The folder exists -> Should be seen as GemsViews
    (output_path / "views").mkdir()
    simulation = parse_simulation(output_path, output_id)
    assert simulation.output_type == OutputType.GEMS_VIEWS

    # Recreates ZIP to test it too
    output_archived_path.unlink()
    zipped_id = "20250522-1009eco"
    shutil.make_archive(str(output_folder / zipped_id), "zip", root_dir=output_folder / output_id)
    output_archived_path = output_folder / f"{zipped_id}.zip"

    simulation = parse_simulation_zip(output_archived_path)
    assert simulation.output_type == OutputType.GEMS_VIEWS


def test_parse_xpansion_simulation(empty_study_880: FileStudy) -> None:
    """
    Ensures we're able to parse an Xpansion simulation
    """
    output_id = "20250521-1009exp-fake_output"
    study_path = empty_study_880.config.path
    _set_up_output(study_path, output_id)

    output = study_path / "output" / output_id

    # 1st case: no `out.json` file, no `checkIntegrity.txt` files -> Simulation in error
    simulation = parse_simulation(output, output_id)

    assert simulation.error
    assert simulation.mode == Mode.EXPANSION
    assert not simulation.xpansion

    # 2nd case: a wrongly formatted `out.json` file -> Simulation in error
    (output / "expansion").mkdir()
    json_path = output / "expansion" / "out.json"
    json_path.write_text("This is not a valid JSON file")
    simulation = parse_simulation(output, output_id)
    assert simulation.error
    assert not simulation.xpansion

    # 3rd case: a correctly formatted `out.json` file but the `version` key is missing -> Simulation in error
    json_path.write_text('{"antares_xpansion": {"wrong_key": "1.0.0"}}')
    simulation = parse_simulation(output, output_id)
    assert simulation.error
    assert not simulation.xpansion

    # 4th case: The `version` key is present, but the `solution` one is missing -> Simulation in error
    json_path.write_text('{"antares_xpansion": {"version": "1.0.0"}}')
    simulation = parse_simulation(output, output_id)
    assert simulation.error
    assert simulation.xpansion == "1.0.0"

    # 5th case: Everything is present -> Simulation should be a success even if the `checkIntegrity` file is missing
    json_path.write_text('{"antares_xpansion": {"version": "1.0.0"}, "solution": ""}')
    simulation = parse_simulation(output, output_id)
    assert not simulation.error
    assert simulation.xpansion == "1.0.0"


def _assert_mapping_equals(left: Mapping[str, Iterable[str]], right: Mapping[str, Iterable[str]]) -> None:
    """Custom comparator to compare just the mapping, content, when the exact iterable type can be different."""
    for k, v in left.items():
        assert k in right
        assert list(v) == list(right[k])
    for k, v in right.items():
        assert k in left


def test_config_to_study_index_8_8() -> None:
    config = FileStudyTreeConfig(
        study_path=Path(),
        path=Path(),
        study_id="my-study",
        version=STUDY_VERSION_8_8,
        areas={
            "be": AreaConfig(
                name="BE",
                links={"fr": LinkConfig()},
                thermals=[ThermalCluster(id="Nuclear", name="Nuclear")],
                renewables=[RenewableCluster(id="Wind", name="Wind")],
                filters_synthesis=[],
                filters_year=[],
                st_storages=[STStorage(id="battery", name="Battery")],
                st_storages_additional_constraints={},
            ),
            "fr": AreaConfig(
                name="FR",
                links={},
                thermals=[],
                renewables=[],
                filters_synthesis=[],
                filters_year=[],
                st_storages=[STStorage(id="battery", name="Battery")],
                st_storages_additional_constraints={},
            ),
        },
        bindings=[
            BindingConstraintConfig.from_constraint(
                BindingConstraint.model_validate({"name": "Constraint", "group": "BCGroup"})
            )
        ],
    )

    index = config.to_study_index()
    assert list(index.area_ids) == ["be", "fr"]
    assert list(index.link_ids) == ["be / fr"]
    _assert_mapping_equals(index.thermal_ids, {"be": ["nuclear"], "fr": []})
    _assert_mapping_equals(index.renewable_ids, {"be": ["wind"], "fr": []})
    _assert_mapping_equals(index.storage_ids, {"be": ["battery"], "fr": ["battery"]})
    assert list(index.bc_group_ids) == ["bcgroup"]
    assert list(index.sts_constraint_ids) == []


def test_config_to_study_index_9_2_additional_constraints() -> None:
    config = FileStudyTreeConfig(
        study_path=Path(),
        path=Path(),
        study_id="my-study",
        version=STUDY_VERSION_9_2,
        areas={
            "be": AreaConfig(
                name="BE",
                links={},
                thermals=[ThermalCluster(id="Nuclear", name="Nuclear")],
                renewables=[RenewableCluster(id="Wind", name="Wind")],
                filters_synthesis=[],
                filters_year=[],
                st_storages=[STStorage(id="battery", name="Battery")],
                st_storages_additional_constraints={
                    "battery": [STStorageAdditionalConstraint.model_validate({"name": "STSConstraint"})]
                },
            ),
        },
    )

    index = config.to_study_index()
    assert list(index.area_ids) == ["be"]
    assert list(index.link_ids) == []
    _assert_mapping_equals(index.thermal_ids, {"be": ["nuclear"]})
    _assert_mapping_equals(index.renewable_ids, {"be": ["wind"]})
    _assert_mapping_equals(index.storage_ids, {"be": ["battery"]})
    assert list(index.bc_group_ids) == []

    assert list(index.sts_constraint_ids) == ["be"]
    assert list(index.sts_constraint_ids["be"]) == ["battery"]
    assert list(index.sts_constraint_ids["be"]["battery"]) == ["stsconstraint"]


def test_ramp_fields_round_trip_at_10_3() -> None:
    """Ramping parameters use the solver's INI key names and round trip through parse/serialize."""
    ini_data = {
        "name": "test",
        "group": ThermalClusterGroup.GAS,
        "ramping-enabled": True,
        "max-upward-power-ramping-rate": 10.5,
        "power-increase-cost": 1.0,
        "power-decrease-cost": 2.0,
    }

    cluster = parse_thermal_cluster(study_version=STUDY_VERSION_10_3, data=ini_data)
    assert cluster.ramping_enabled is True
    assert cluster.max_upward_power_ramping_rate == 10.5
    assert cluster.max_downward_power_ramping_rate == 0.0
    assert cluster.power_increase_cost == 1.0
    assert cluster.power_decrease_cost == 2.0

    serialized = serialize_thermal_cluster(STUDY_VERSION_10_3, cluster)
    assert serialized["ramping-enabled"] is True
    assert serialized["max-upward-power-ramping-rate"] == 10.5
    assert serialized["power-increase-cost"] == 1.0
    assert serialized["power-decrease-cost"] == 2.0
    assert serialized["max-downward-power-ramping-rate"] == 0.0


@pytest.mark.parametrize(
    "ini_key",
    [
        "ramping-enabled",
        "max-upward-power-ramping-rate",
        "max-downward-power-ramping-rate",
        "power-increase-cost",
        "power-decrease-cost",
    ],
)
@pytest.mark.parametrize("version", [STUDY_VERSION_10_2])
def test_ramp_fields_are_rejected_below_10_3(ini_key: str, version: StudyVersion) -> None:
    value = True if ini_key == "ramping-enabled" else 1.0
    with pytest.raises(InvalidFieldForVersionError, match="is not a valid field for study version"):
        parse_thermal_cluster(study_version=version, data={"name": "test", ini_key: value})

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
import pytest

from antarest.study.business.model.reserve_certification_model import ThermalReserveCertification
from antarest.study.business.model.reserve_definition_model import (
    ReserveDefinitionCreation,
    ReserveDefinitionId,
    ReserveType,
)
from antarest.study.business.model.thermal_cluster_model import ThermalClusterCreation
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.model import STUDY_VERSION_9_3, STUDY_VERSION_10_2
from antarest.study.storage.variantstudy.model.command.create_area import CreateArea
from antarest.study.storage.variantstudy.model.command.create_cluster import CreateCluster
from antarest.study.storage.variantstudy.model.command.create_reserve_definition import CreateReserveDefinition
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command.replace_thermal_reserve_certifications import (
    ReplaceThermalReserveCertifications,
)
from antarest.study.storage.variantstudy.model.command.replace_thermal_reserve_symmetries import (
    ReplaceThermalReserveSymmetries,
)
from antarest.study.storage.variantstudy.model.command_context import CommandContext


def _set_up(dao: StudyDao, command_context: CommandContext) -> None:
    version = dao.get_version()
    # Create area `fr`
    cmd1 = CreateArea(area_name="FR", command_context=command_context, study_version=version)
    output = cmd1.apply(dao)
    assert output.status
    # Create 2 thermals inside area `fr`
    for thermal_name in ["th1", "th2"]:
        cmd: ICommand = CreateCluster(
            area_id="fr",
            parameters=ThermalClusterCreation(name=thermal_name),
            command_context=command_context,
            study_version=version,
        )
        output = cmd.apply(dao)
        assert output.status
    # Create 4 reserves inside area `fr`
    for reserve_name in ["r1", "r2", "r3", "r4"]:
        cmd = CreateReserveDefinition(
            area_id="fr",
            parameters=ReserveDefinitionCreation(name=reserve_name, type=ReserveType.UP),
            command_context=command_context,
            study_version=version,
        )
        output = cmd.apply(dao)
        assert output.status
    # A cluster can only be symmetric on reserves it is certified for, so certify every pair.
    cmd = ReplaceThermalReserveCertifications(
        area_id="fr",
        certifications={
            ReserveDefinitionId(reserve_name): {
                "th1": ThermalReserveCertification(),
                "th2": ThermalReserveCertification(),
            }
            for reserve_name in ["r1", "r2", "r3", "r4"]
        },
        command_context=command_context,
        study_version=version,
    )
    output = cmd.apply(dao)
    assert output.status


def test_nominal_case(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    _set_up(dao_10_2, command_context)

    # Get reserves at first to check the current state
    all_result = dao_10_2.get_all_thermal_reserve_symmetries()
    assert all_result == {}

    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={"th1": [["r1", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert output.status

    # Check the symmetries
    all_result = dao_10_2.get_all_thermal_reserve_symmetries()
    assert all_result == {"fr": {"th1": [["r1", "r2"]]}}

    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={"th1": [["r2", "r3"], ["r4", "r1"]], "th2": [["r1", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert output.status

    # Check the symmetries
    all_result = dao_10_2.get_all_thermal_reserve_symmetries()
    assert all_result == {"fr": {"th1": [["r2", "r3"], ["r1", "r4"]], "th2": [["r1", "r2"]]}}

    # Ensures replacing existing data with new one erases the old values
    new_symmetries = {"th2": [["r1", "r3", "r4"]]}

    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries=new_symmetries,
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert output.status

    result = dao_10_2.get_thermal_reserve_symmetries("fr")
    assert result == new_symmetries

    # Ensures we're able to remove all certifications
    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert output.status

    result = dao_10_2.get_thermal_reserve_symmetries("fr")
    assert result == {}


def test_error_cases(dao_10_2: StudyDao, command_context: CommandContext) -> None:
    _set_up(dao_10_2, command_context)

    # Wrong version
    with pytest.raises(ValueError, match="study version before 10.2"):
        ReplaceThermalReserveSymmetries(
            area_id="fr",
            symmetries={"th1": [["r1", "r2"]]},
            command_context=command_context,
            study_version=STUDY_VERSION_9_3,
        )

    # Wrong area
    cmd: ICommand = ReplaceThermalReserveSymmetries(
        area_id="fake_area",
        symmetries={"th1": [["r1", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert not output.status
    assert "Area is not found: 'fake_area'" in output.message

    # Wrong reserve
    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={"th1": [["fake_reserve", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert not output.status
    assert "Reserve definition 'fake_reserve' not found in area 'fr'" in output.message

    # Wrong cluster
    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={"fake_thermal": [["r1", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert not output.status
    assert "Thermal cluster 'fake_thermal' not found in area 'fr'" in output.message

    # 1- Removes certifications for reserve "r2", "r3" and "r4" -> Should work
    cmd = ReplaceThermalReserveCertifications(
        area_id="fr",
        certifications={ReserveDefinitionId("r1"): {"th1": ThermalReserveCertification()}},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert output.status
    # 2- Try to save a symmetry linking reserve "r1" and "r2" -> Should raise as "r2" is not certified.
    cmd = ReplaceThermalReserveSymmetries(
        area_id="fr",
        symmetries={"th1": [["r1", "r2"]]},
        command_context=command_context,
        study_version=STUDY_VERSION_10_2,
    )
    output = cmd.apply(dao_10_2)
    assert not output.status
    assert "Certifications for reserve(s) '{'r2'}' on thermal 'th1' not found in area 'fr'" in output.message

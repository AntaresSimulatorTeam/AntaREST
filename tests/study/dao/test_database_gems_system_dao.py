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
import re
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
import pytest
from sqlalchemy.orm import Session

from antarest.core.exceptions import (
    GemsConnectedObjectDeletionNotAllowed,
    GemsInvalidConnection,
    GemsInvalidParameterValue,
    GemsParameterNotFound,
    GemsParameterValueIsConstantButShouldNotBe,
    GemsSystemAlreadyExists,
    GemsSystemNotFound,
)
from antarest.core.utils.polars import read_gems_tsv
from antarest.matrixstore.service import ISimpleMatrixService
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.business.model.gems.system import (
    GemsComponent,
    GemsComponentConnection,
    GemsParameters,
    GemsSystem,
)
from antarest.study.business.model.thermal_cluster_model import ThermalCluster, initialize_thermal_cluster
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.dao.database.database_study_dao import DatabaseStudyDao
from tests.study.dao.conftest import (
    DATA_SERIES_PATH,
    add_file_content_to_matrix_store,
    add_legacy_objects_to_study_dao,
    add_library_file_to_study_dao,
    add_system_file_to_study_dao,
    add_taxonomy_file_to_study_dao,
    build_db_dao_10_2,
    check_gems_system_integrity,
)
from tests.study.dao.utils import save_area


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_cannot_replace_system(dao_10_2: StudyDao) -> None:
    dao = dao_10_2

    # First, ensure there is no system in the study
    assert dao.get_system() is None
    assert dao.get_components() == []

    system = add_system_file_to_study_dao(dao)

    # Ensures we cannot replace a system once it already exists in a study
    with pytest.raises(GemsSystemAlreadyExists, match="A system file already exists for study"):
        dao.save_system(system)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_system_is_not_saved_if_an_error_is_raised(dao_10_2: StudyDao) -> None:
    dao = dao_10_2

    add_library_file_to_study_dao(dao)

    # Ensures the system is not saved if an error is raised during the save process
    falsy_component = GemsComponent(id="dsr", model="andromede-v1-models-weo-hybrid.missing_model")
    system = GemsSystem(id="sys_id", components=[falsy_component])

    with pytest.raises(Exception):
        dao.save_system(system)

    assert dao.get_system() is None

    # Fix component and save again
    fixed_component = GemsComponent(id="dsr", model="andromede-v1-models-weo-hybrid.dsr")
    system = GemsSystem(id="sys_id", components=[fixed_component])
    dao.save_system(system)
    assert dao.get_system() is not None


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_save_and_load_system(dao_10_2: StudyDao, matrix_service: ISimpleMatrixService) -> None:
    dao = dao_10_2

    add_system_file_to_study_dao(dao)

    saved_system = dao.get_system()
    assert saved_system is not None
    check_gems_system_integrity(saved_system, matrix_service)

    # `get_components` should return the same components as `get_system`
    components = dao.get_components()
    assert components == saved_system.components

    max_load_parameter = saved_system.components[0].parameters[1]
    assert max_load_parameter.id == "max_load"
    assert isinstance(max_load_parameter.value, str)

    p_max_parameter = saved_system.components[1].parameters[1]
    assert p_max_parameter.id == "p_max"
    assert isinstance(p_max_parameter.value, str)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_cannot_save_components_without_system(dao_10_2: StudyDao) -> None:
    dao = dao_10_2

    assert dao.get_system() is None

    new_component = GemsComponent.model_validate({"id": "comp3", "model": "library.model3"})
    with pytest.raises(GemsSystemNotFound, match="No system configuration found for study"):
        dao.save_components([new_component])


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_save_components_fully_replaces_existing_ones(dao_10_2: StudyDao) -> None:
    dao = dao_10_2

    add_system_file_to_study_dao(dao)

    updated_comp1 = GemsComponent.model_validate(
        {
            "id": "comp1",
            "model": "andromede-v1-models-weo-hybrid.dsr",
            "parameters": [
                {"id": "param4", "time-dependent": False, "scenario-dependent": False, "value": 7.0},
            ],
        }
    )
    new_comp3 = GemsComponent.model_validate(
        {
            "id": "comp3",
            "model": "andromede-v1-models-weo-hybrid.electrolyser",
            "parameters": [
                {"id": "param5", "time-dependent": False, "scenario-dependent": False, "value": 8.0},
            ],
            "properties": [
                {"id": "prop4", "value": "third_component"},
            ],
        }
    )
    dao.save_components([updated_comp1, new_comp3])

    components = dao.get_components()
    assert components is not None
    assert len(components) == 2
    assert {component.id for component in components} == {"comp1", "comp3"}

    first_component = components[0]
    assert first_component.id == "comp1"
    assert first_component.model == "andromede-v1-models-weo-hybrid.dsr"
    assert first_component.scenario_group is None
    assert first_component.parameters is not None
    assert len(first_component.parameters) == 1
    assert first_component.parameters[0].id == "param4"
    assert first_component.parameters[0].value == 7.0
    assert first_component.properties == []

    third_component = components[1]
    assert third_component.id == "comp3"
    assert third_component.model == "andromede-v1-models-weo-hybrid.electrolyser"
    assert third_component.scenario_group is None
    assert third_component.parameters is not None
    assert third_component.parameters[0].id == "param5"
    assert third_component.parameters[0].value == 8.0
    assert third_component.properties is not None
    assert third_component.properties[0].id == "prop4"
    assert third_component.properties[0].value == "third_component"


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_connections_are_optional(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    system = GemsSystem.model_validate({"id": "sys_id", "components": []})
    dao.save_system(system)

    loaded_system = dao.get_system()
    assert loaded_system is not None
    assert loaded_system.connections == []


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_connections_can_link_2_ports_of_the_same_component(dao_10_2: StudyDao) -> None:
    dao = dao_10_2

    add_taxonomy_file_to_study_dao(dao)
    library = GemsLibrary.model_validate(
        {
            "id": "test_lib_id",
            "taxonomy": "antares_legacy_taxonomy",
            "models": [
                {
                    "id": "dsr",
                    "taxonomy-category": "consumption",
                    "properties": [],
                    "parameters": [],
                    "ports": [{"id": "port1", "type": "flow"}, {"id": "port2", "type": "flow"}],
                }
            ],
        }
    )
    dao.save_library(library)

    component = GemsComponent.model_validate({"id": "dsr", "model": "test_lib_id.dsr"})

    self_connection = GemsComponentConnection(component1="dsr", port1="port1", component2="dsr", port2="port2")
    system = GemsSystem.model_validate({"id": "sys_id", "components": [component], "connections": [self_connection]})

    dao.save_system(system)
    assert dao.get_system() is not None


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_cannot_have_duplicated_connections(dao_10_2: StudyDao) -> None:

    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    component1 = GemsComponent.model_validate({"id": "dsr", "model": "andromede-v1-models-weo-hybrid.dsr"})
    component2 = GemsComponent.model_validate(
        {"id": "electrolyser", "model": "andromede-v1-models-weo-hybrid.electrolyser"}
    )

    connection = GemsComponentConnection(
        component1="dsr", port1="balance_port", component2="electrolyser", port2="hydrogen_port"
    )
    duplicated_connection = connection.model_copy()

    system = GemsSystem.model_validate(
        {
            "id": "sys_id",
            "components": [component1, component2],
            "connections": [connection, duplicated_connection],
        }
    )

    with pytest.raises(
        GemsInvalidConnection,
        match="Connection between 'dsr.balance_port' and 'electrolyser.hydrogen_port' is declared more than once",
    ):
        dao.save_system(system)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_symmetric_connections_are_detected_as_identical(dao_10_2: StudyDao) -> None:

    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    component1 = GemsComponent.model_validate({"id": "dsr", "model": "andromede-v1-models-weo-hybrid.dsr"})
    component2 = GemsComponent.model_validate(
        {"id": "electrolyser", "model": "andromede-v1-models-weo-hybrid.electrolyser"}
    )

    connection = GemsComponentConnection(
        component1="dsr", port1="balance_port", component2="electrolyser", port2="hydrogen_port"
    )
    symmetric_connection = GemsComponentConnection(
        component1="electrolyser", port1="hydrogen_port", component2="dsr", port2="balance_port"
    )
    system = GemsSystem.model_validate(
        {
            "id": "sys_id",
            "components": [component1, component2],
            "connections": [connection, symmetric_connection],
        }
    )

    with pytest.raises(
        GemsInvalidConnection,
        match="Connection between 'dsr.balance_port' and 'electrolyser.hydrogen_port' is declared more than once",
    ):
        dao.save_system(system)


def _two_electrolysers_system(*connections: tuple[str, str]) -> GemsSystem:
    """Builds a system with 2 electrolysers `e1` and `e2`, connected through the given (port1, port2) couples."""
    model = "andromede-v1-models-weo-hybrid.electrolyser"
    return GemsSystem.model_validate(
        {
            "id": "sys_id",
            "components": [{"id": "e1", "model": model}, {"id": "e2", "model": model}],
            "connections": [
                {"component1": "e1", "port1": port1, "component2": "e2", "port2": port2} for port1, port2 in connections
            ],
        }
    )


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_crossed_ports_are_distinct_connections(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    system = _two_electrolysers_system(("power_port", "hydrogen_port"), ("hydrogen_port", "power_port"))
    dao.save_system(system)

    saved_system = dao.get_system()
    assert saved_system is not None
    assert len(saved_system.connections) == 2


def test_two_studies_can_have_the_same_connection(db_session: Session, matrix_service: ISimpleMatrixService) -> None:
    system = _two_electrolysers_system(("power_port", "hydrogen_port"))
    for _ in range(2):
        dao = build_db_dao_10_2(db_session, matrix_service)
        add_library_file_to_study_dao(dao)
        dao.save_system(system)
        assert dao.get_system() is not None


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_connections_cannot_link_a_port_of_a_component_to_itself(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    component = GemsComponent.model_validate({"id": "dsr", "model": "andromede-v1-models-weo-hybrid.dsr"})

    self_loop_connection = GemsComponentConnection(
        component1="dsr", port1="balance_port", component2="dsr", port2="balance_port"
    )
    system = GemsSystem.model_validate(
        {"id": "sys_id", "components": [component], "connections": [self_loop_connection]}
    )

    with pytest.raises(
        GemsInvalidConnection, match="A connection cannot link the port 'balance_port' of component 'dsr' to itself"
    ):
        dao.save_system(system)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_connections_must_link_2_existing_components(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    component = GemsComponent.model_validate({"id": "dsr", "model": "andromede-v1-models-weo-hybrid.dsr"})

    connection = GemsComponentConnection(
        component1="dsr", port1="hydrogen_port", component2="non_existing_component", port2="hydrogen_port"
    )
    system = GemsSystem.model_validate({"id": "sys_id", "components": [component], "connections": [connection]})

    with pytest.raises(
        GemsInvalidConnection,
        match=re.escape("Connection(s) reference non-existing component(s): ['non_existing_component']"),
    ):
        dao.save_system(system)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_deleting_a_cluster_removes_its_connections(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)
    add_legacy_objects_to_study_dao(dao)
    coal_cluster = ThermalCluster(id="coal_cluster", name="Coal_Cluster")
    initialize_thermal_cluster(coal_cluster, dao.get_version())
    dao.save_thermals({"west": [coal_cluster]})
    dao.save_system(
        GemsSystem.model_validate(
            {
                "id": "sys_id",
                "components": [{"id": "electrolyser", "model": "andromede-v1-models-weo-hybrid.electrolyser"}],
                "area-connections": [{"component": "electrolyser", "port": "hydrogen_port", "area": "west"}],
                "thermal-capacity-connections": [
                    {
                        "component": "electrolyser",
                        "port": "power_port",
                        "thermal-component": {"area": "west", "cluster-id": "gas_cluster"},
                    },
                    {
                        "component": "electrolyser",
                        "port": "hydrogen_port",
                        "thermal-component": {"area": "west", "cluster-id": "coal_cluster"},
                    },
                ],
            }
        )
    )
    system_before = dao.get_system()
    assert system_before is not None
    assert {c.thermal_component.cluster_id for c in system_before.thermal_capacity_connections} == {
        "gas_cluster",
        "coal_cluster",
    }

    dao.delete_thermal("west", "gas_cluster")

    system = dao.get_system()
    assert system is not None
    # Only the connection to the deleted cluster is removed
    assert {c.thermal_component.cluster_id for c in system.thermal_capacity_connections} == {"coal_cluster"}
    assert system.area_connections == system_before.area_connections


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_deleting_an_area_removes_its_connections_and_the_ones_of_its_clusters(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)
    system_before = dao.get_system()
    assert system_before is not None
    assert [(c.component, c.port, c.area) for c in system_before.area_connections] == [
        ("electrolyser", "hydrogen_port", "west-h2"),
        ("electrolyser", "power_port", "west"),
    ]
    assert [
        (c.component, c.thermal_component.area, c.thermal_component.cluster_id)
        for c in system_before.thermal_capacity_connections
    ] == [("electrolyser", "west", "gas_cluster")]

    dao.delete_area("west")

    system = dao.get_system()
    assert system is not None
    assert system.thermal_capacity_connections == []
    assert [(c.component, c.port, c.area) for c in system.area_connections] == [
        ("electrolyser", "hydrogen_port", "west-h2")
    ]
    # Components stay in the system
    assert [component.id for component in system.components] == ["dsr", "electrolyser", "electrolyser2"]


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
@pytest.mark.parametrize(
    "section, connections, error_msg",
    [
        pytest.param(
            "area-connections",
            [{"component": "unknown", "port": "power_port", "area": "west"}],
            "area-connections: component 'unknown' does not exist",
            id="unknown_component",
        ),
        pytest.param(
            "area-connections",
            [{"component": "dsr", "port": "balance_port", "area": "unknown"}],
            "Component 'dsr' is connected to a non-existing area 'unknown'",
            id="unknown_area",
        ),
        pytest.param(
            "thermal-capacity-connections",
            [
                {
                    "component": "dsr",
                    "port": "balance_port",
                    "thermal-component": {"area": "west", "cluster-id": "unknown"},
                }
            ],
            "Component 'dsr' is connected to a non-existing thermal cluster 'unknown' in area 'west'",
            id="unknown_cluster",
        ),
        pytest.param(
            "thermal-capacity-connections",
            [
                {
                    "component": "dsr",
                    "port": "balance_port",
                    "thermal-component": {"area": "unknown", "cluster-id": "gas_cluster"},
                }
            ],
            "Component 'dsr' is connected to a non-existing thermal cluster 'gas_cluster' in area 'unknown'",
            id="unknown_cluster_area",
        ),
        pytest.param(
            "thermal-capacity-connections",
            [
                {
                    "component": "dsr",
                    "port": "balance_port",
                    "thermal-component": {"area": "West", "cluster-id": "Gas_Cluster"},
                }
            ],
            "Component 'dsr' is connected to a non-existing thermal cluster 'Gas_Cluster' in area 'west'",
            id="cluster_id_not_lowercased",
        ),
        pytest.param(
            "area-connections",
            [
                {"component": "dsr", "port": "balance_port", "area": "west"},
                {"component": "dsr", "port": "balance_port", "area": "west-h2"},
            ],
            "area-connections: port 'balance_port' of component 'dsr' is connected more than once",
            id="port_connected_twice",
        ),
    ],
)
def test_cannot_save_invalid_legacy_connections(
    dao_10_2: StudyDao, section: str, connections: list[dict[str, Any]], error_msg: str
) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)
    add_legacy_objects_to_study_dao(dao)

    system = GemsSystem.model_validate(
        {
            "id": "sys_id",
            "components": [{"id": "dsr", "model": "andromede-v1-models-weo-hybrid.dsr"}],
            section: connections,
        }
    )

    with pytest.raises(GemsInvalidConnection, match=error_msg):
        dao.save_system(system)


@pytest.mark.parametrize("dao_builder", ["fs"], indirect=True)
def test_cannot_delete_legacy_objects_connected_to_gems_in_filesystem_studies(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    system = add_system_file_to_study_dao(dao)

    with pytest.raises(
        GemsConnectedObjectDeletionNotAllowed,
        match="Cluster 'gas_cluster' is not allowed to be deleted, because the following GEMS components"
        " are connected to it: 'electrolyser'",
    ):
        dao.delete_thermal("west", "gas_cluster")
    with pytest.raises(
        GemsConnectedObjectDeletionNotAllowed,
        match="Area 'west-h2' is not allowed to be deleted, because the following GEMS components"
        " are connected to it: 'electrolyser'",
    ):
        dao.delete_area("west-h2")

    # Nothing has been deleted
    assert set(dao.get_all_area_ids()) >= {"west", "west-h2"}
    assert "gas_cluster" in dao.get_all_thermals()["west"]
    assert dao.get_system() == system

    # Legacy objects that are not connected to GEMS components can still be deleted
    save_area(dao, "east")
    dao.delete_area("east")
    assert "east" not in dao.get_all_area_ids()


@pytest.mark.parametrize("dao_builder", ["fs"], indirect=True)
def test_cannot_delete_area_whose_clusters_are_connected_to_gems_in_filesystem_studies(
    dao_10_2: StudyDao,
) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)
    add_legacy_objects_to_study_dao(dao)
    # The area is only referenced through its thermal cluster
    system = GemsSystem.model_validate(
        {
            "id": "sys_id",
            "components": [{"id": "electrolyser", "model": "andromede-v1-models-weo-hybrid.electrolyser"}],
            "thermal-capacity-connections": [
                {
                    "component": "electrolyser",
                    "port": "power_port",
                    "thermal-component": {"area": "west", "cluster-id": "gas_cluster"},
                }
            ],
        }
    )
    dao.save_system(system)

    with pytest.raises(
        GemsConnectedObjectDeletionNotAllowed,
        match="Area 'west' is not allowed to be deleted, because the following GEMS components"
        " are connected to it: 'electrolyser'",
    ):
        dao.delete_area("west")

    # Nothing has been deleted
    assert "west" in dao.get_all_area_ids()
    assert dao.get_system() == system


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_parameter_value_can_reference_an_existing_data_series(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_library_file_to_study_dao(dao)

    data_series_path = DATA_SERIES_PATH / "max_load_values.tsv"
    component = _create_component_with_data_series_path(dao, "dsr", "param1", data_series_path)

    system = GemsSystem.model_validate({"id": "sys_id", "components": [component]})
    dao.save_system(system)

    components = dao.get_components()
    assert components[0].parameters is not None
    # The stored value is now the matrix id, not the file path nor its content.
    matrix_id = components[0].parameters[0].value
    assert isinstance(matrix_id, str)
    assert matrix_id != str(data_series_path)

    expected_values = np.loadtxt(data_series_path, delimiter=",", ndmin=2)
    assert np.array_equal(dao.get_parameter_series("dsr", "param1"), expected_values)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_matrices_are_isolated_between_studies(dao_10_2: StudyDao, db_dao: DatabaseStudyDao) -> None:
    # `dao_10_2` and `db_dao` point to two distinct studies sharing the same matrix store.
    max_load_path = DATA_SERIES_PATH / "max_load_values.tsv"
    time_and_scenario_matrix_path = DATA_SERIES_PATH / "time-and-scenario-dependent-example.csv"
    first_component = _create_component_with_data_series_path(dao_10_2, "dsr", "param1", max_load_path)
    second_component = _create_component_with_data_series_path(db_dao, "dsr", "param1", time_and_scenario_matrix_path)

    add_library_file_to_study_dao(dao_10_2)
    dao_10_2.save_system(GemsSystem.model_validate({"id": "sys_id", "components": [first_component]}))

    add_library_file_to_study_dao(db_dao)
    db_dao.save_system(GemsSystem.model_validate({"id": "sys_id", "components": [second_component]}))

    first_expected = read_gems_tsv(max_load_path).to_numpy()
    second_expected = read_gems_tsv(time_and_scenario_matrix_path).to_numpy()

    assert np.array_equal(dao_10_2.get_parameter_series("dsr", "param1").to_numpy(), first_expected)
    assert np.array_equal(db_dao.get_parameter_series("dsr", "param1").to_numpy(), second_expected)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_get_parameter_value_raises_when_component_or_parameter_not_found(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    with pytest.raises(GemsParameterNotFound, match="Parameter 'unknown' not found for component 'dsr'"):
        dao.get_parameter_series("dsr", "unknown")

    with pytest.raises(GemsParameterNotFound, match="Parameter 'max_load' not found for component 'unknown'"):
        dao.get_parameter_series("unknown", "max_load")


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_get_parameter_value_raises_when_parameter_is_a_constant(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    with pytest.raises(
        GemsParameterValueIsConstantButShouldNotBe,
        match="Parameter 'curtailment_price' had this constant value: 10.0 but should be time and/or scenario dependent",
    ):
        dao.get_parameter_series("dsr", "curtailment_price")


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_set_parameter_series_nominal_case(dao_10_2: StudyDao, matrix_service: ISimpleMatrixService) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    new_matrix = pl.DataFrame({"0": [1.0, 2.0], "1": [3.0, 4.0]})
    new_matrix_id = matrix_service.create(new_matrix)

    dao.set_parameter_series("dsr", "max_load", time_dependent=True, scenario_dependent=True, matrix_id=new_matrix_id)

    assert np.array_equal(dao.get_parameter_series("dsr", "max_load").to_numpy(), new_matrix.to_numpy())

    dsr_component = next(c for c in dao.get_components() if c.id == "dsr")
    max_load_parameter = next(p for p in dsr_component.parameters if p.id == "max_load")
    assert max_load_parameter.value == new_matrix_id


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_set_parameter_series_raises_when_component_or_parameter_not_found(
    dao_10_2: StudyDao, matrix_service: ISimpleMatrixService
) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    matrix_id = matrix_service.create(pl.DataFrame({"0": [1.0]}))

    with pytest.raises(GemsParameterNotFound, match="Parameter 'unknown' not found for component 'dsr'"):
        dao.set_parameter_series("dsr", "unknown", time_dependent=True, scenario_dependent=False, matrix_id=matrix_id)

    with pytest.raises(GemsParameterNotFound, match="Parameter 'max_load' not found for component 'unknown'"):
        dao.set_parameter_series(
            "unknown", "max_load", time_dependent=True, scenario_dependent=False, matrix_id=matrix_id
        )


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_set_parameter_series_raises_when_dependency_flags_are_both_false(
    dao_10_2: StudyDao, matrix_service: ISimpleMatrixService
) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    matrix_id = matrix_service.create(pl.DataFrame({"0": [1.0]}))

    with pytest.raises(
        GemsInvalidParameterValue,
        match="Parameter 'max_load' must be time- and/or scenario-dependent to hold a matrix value",
    ):
        dao.set_parameter_series("dsr", "max_load", time_dependent=False, scenario_dependent=False, matrix_id=matrix_id)


@pytest.mark.parametrize("dao_builder", ["db"], indirect=True)
def test_are_parameter_flags_valid(dao_10_2: StudyDao, matrix_service: ISimpleMatrixService) -> None:
    dao = dao_10_2
    add_system_file_to_study_dao(dao)

    # When both flags are True, all possible flag combinations are valid
    assert dao.are_parameter_flags_valid("dsr", "max_load", time_dependent=True, scenario_dependent=False)
    assert dao.are_parameter_flags_valid("dsr", "max_load", time_dependent=False, scenario_dependent=True)
    assert dao.are_parameter_flags_valid("dsr", "max_load", time_dependent=True, scenario_dependent=True)
    assert dao.are_parameter_flags_valid("dsr", "max_load", time_dependent=False, scenario_dependent=False)

    # When both flags are False, the only valid combination is when the parameter is not time- and scenario-dependent
    assert dao.are_parameter_flags_valid("dsr", "curtailment_price", time_dependent=False, scenario_dependent=False)
    assert (
        dao.are_parameter_flags_valid("dsr", "curtailment_price", time_dependent=False, scenario_dependent=True)
        is False
    )
    assert (
        dao.are_parameter_flags_valid("dsr", "curtailment_price", time_dependent=True, scenario_dependent=True) is False
    )
    assert (
        dao.are_parameter_flags_valid("dsr", "curtailment_price", time_dependent=True, scenario_dependent=False)
        is False
    )

    with pytest.raises(GemsParameterNotFound, match="Parameter 'non_existing_parameter' not found for component 'dsr'"):
        dao.are_parameter_flags_valid("dsr", "non_existing_parameter", time_dependent=True, scenario_dependent=True)


def _create_component_with_data_series_path(
    dao: StudyDao, component_id: str, parameter_id: str, csv_path: Path
) -> GemsComponent:
    parameter = GemsParameters.model_validate(
        {"id": parameter_id, "time-dependent": True, "scenario-dependent": False, "value": str(csv_path)},
    )
    add_file_content_to_matrix_store(dao, parameter, csv_path)

    return GemsComponent.model_validate(
        {
            "id": component_id,
            "model": "andromede-v1-models-weo-hybrid.dsr",
            "parameters": [
                parameter,
            ],
        }
    )

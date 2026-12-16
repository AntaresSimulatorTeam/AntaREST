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
import json
from typing import Any, List, NoReturn, Sequence, TypeAlias

from polars import DataFrame
from sqlalchemy import CursorResult, Row, delete, insert, select, update
from sqlalchemy.exc import IntegrityError
from typing_extensions import override

from antarest.core.exceptions import (
    GemsInvalidComponents,
    GemsInvalidConnection,
    GemsInvalidParameterValue,
    GemsParameterNotFound,
    GemsParameterValueIsConstantButShouldNotBe,
    GemsSystemAlreadyExists,
    GemsSystemNotFound,
)
from antarest.study.business.model.gems.system import (
    GemsAreaConnection,
    GemsComponent,
    GemsComponentConnection,
    GemsSystem,
    GemsThermalCapacityConnection,
    split_library_and_model_id,
)
from antarest.study.dao.api.gems_system_dao import GemsSystemDao
from antarest.study.dao.database.dao_context import DatabaseDaoBase
from antarest.study.dao.database.models.gems.library import (
    GEMS_MODELS_PARAMETERS_TABLE,
    GEMS_MODELS_PORTS_TABLE,
)
from antarest.study.dao.database.models.gems.system import (
    GEMS_AREA_CONNECTIONS_TABLE,
    GEMS_COMPONENT_CONNECTIONS_TABLE,
    GEMS_COMPONENT_PARAMETERS_TABLE,
    GEMS_COMPONENT_PROPERTIES_TABLE,
    GEMS_COMPONENTS_TABLE,
    GEMS_SYSTEM_METADATA_TABLE,
    GEMS_THERMAL_CAPACITY_CONNECTIONS_TABLE,
)
from antarest.study.dao.database.models.thermal import THERMAL_CLUSTER_TABLE

METADATA_TABLE = GEMS_SYSTEM_METADATA_TABLE
DbRows: TypeAlias = list[dict[str, Any]]


def _reorder_connection(connection: GemsComponentConnection) -> GemsComponentConnection:
    endpoint1 = (connection.component1, connection.port1)
    endpoint2 = (connection.component2, connection.port2)
    (component_a, port_a), (component_b, port_b) = sorted((endpoint1, endpoint2))

    return GemsComponentConnection(
        component1=component_a,
        port1=port_a,
        component2=component_b,
        port2=port_b,
    )


def _check_no_duplicated_connections(connections: list[GemsComponentConnection]) -> None:
    seen: set[GemsComponentConnection] = set()
    for connection in connections:
        ordered_connection = _reorder_connection(connection)
        if ordered_connection in seen:
            raise GemsInvalidConnection(
                f"Connection between '{ordered_connection.component1}.{ordered_connection.port1}' and "
                f"'{ordered_connection.component2}.{ordered_connection.port2}' is declared more than once"
            )
        seen.add(ordered_connection)


def _check_components_exist(
    components_library_and_model: dict[str, tuple[str, str]], connections: list[GemsComponentConnection]
) -> None:
    referenced_component_ids = {c for connection in connections for c in (connection.component1, connection.component2)}
    if invalid_component_ids := referenced_component_ids - components_library_and_model.keys():
        raise GemsInvalidConnection(
            f"Connection(s) reference non-existing component(s): {sorted(invalid_component_ids)}"
        )


def _check_connection_does_not_link_port_component_to_itself(connections: list[GemsComponentConnection]) -> None:
    for connection in connections:
        if connection.component1 == connection.component2 and connection.port1 == connection.port2:
            raise GemsInvalidConnection(
                f"A connection cannot link the port '{connection.port1}' of component '{connection.component1}' to itself"
            )


def _check_legacy_connections(
    section: str,
    connections: Sequence[GemsAreaConnection | GemsThermalCapacityConnection],
    component_ids: set[str],
) -> None:
    connected_ports: set[tuple[str, str]] = set()
    for connection in connections:
        if connection.component not in component_ids:
            raise GemsInvalidConnection(f"{section}: component '{connection.component}' does not exist")
        port = (connection.component, connection.port)
        if port in connected_ports:
            raise GemsInvalidConnection(
                f"{section}: port '{connection.port}' of component '{connection.component}' is connected more than once"
            )
        connected_ports.add(port)


class DatabaseGemsSystemDao(GemsSystemDao, DatabaseDaoBase):
    """Database implementation of GemsSystemDao"""

    @override
    def get_system(self) -> GemsSystem | None:
        # System metadata
        metadata_row = self._get_system_row_if_exists()
        if not metadata_row:
            # No system found, as it is not mandatory to have one, we simply return None.
            return None

        components = self.get_components()
        connections = self._get_connections()
        area_connections = self._get_area_connections()
        thermal_capacity_connections = self._get_thermal_capacity_connections()

        return GemsSystem.model_validate(
            {
                "id": metadata_row.system_id,
                "description": metadata_row.description,
                "components": components,
                "connections": connections,
                "area_connections": area_connections,
                "thermal_capacity_connections": thermal_capacity_connections,
            }
        )

    def _get_system_row_if_exists(self) -> Row[tuple[Any]] | None:
        study_data_id = self._study_data_id
        session = self._db_session

        stmt = select(GEMS_SYSTEM_METADATA_TABLE).where(GEMS_SYSTEM_METADATA_TABLE.c.study_data_id == study_data_id)

        metadata_row = session.execute(stmt).fetchone()
        return metadata_row

    @override
    def get_components(self) -> List[GemsComponent]:
        study_data_id = self._study_data_id
        session = self._db_session

        component_parameters = self._get_components_parameters()
        component_properties = self._get_components_properties()

        components_stmt = select(GEMS_COMPONENTS_TABLE).where(GEMS_COMPONENTS_TABLE.c.study_data_id == study_data_id)
        all_components_rows = session.execute(components_stmt).fetchall()

        if not all_components_rows:
            return []

        components = []
        for component_row in all_components_rows:
            model = f"{component_row.library_id}.{component_row.model_id}"
            args = {
                "id": component_row.component_id,
                "model": model,
                "scenario_group": component_row.scenario_group if component_row.scenario_group else None,
                "parameters": component_parameters.get(component_row.component_id, []),
                "properties": component_properties.get(component_row.component_id, []),
            }
            if component_row.integer_strategy:
                args["integer_strategy"] = json.loads(component_row.integer_strategy)
            current_component = GemsComponent.model_validate(args)

            components.append(current_component)

        return components

    def _get_components_parameters(self) -> dict[str, DbRows]:
        study_data_id = self._study_data_id
        session = self._db_session

        parameters_stmt = select(GEMS_COMPONENT_PARAMETERS_TABLE).where(
            GEMS_COMPONENT_PARAMETERS_TABLE.c.study_data_id == study_data_id
        )
        parameters_rows = session.execute(parameters_stmt).fetchall()
        component_parameters: dict[str, DbRows] = {}
        for parameter_row in parameters_rows:
            is_dataseries = parameter_row.time_dependent or parameter_row.scenario_dependent
            component_parameters.setdefault(parameter_row.component_id, []).append(
                {
                    "id": parameter_row.parameter_id,
                    "time-dependent": parameter_row.time_dependent,
                    "scenario-dependent": parameter_row.scenario_dependent,
                    "value": parameter_row.matrix_id if is_dataseries else parameter_row.value,
                }
            )
        return component_parameters

    def _get_components_properties(self) -> dict[str, DbRows]:
        study_data_id = self._study_data_id
        session = self._db_session

        properties_stmt = select(GEMS_COMPONENT_PROPERTIES_TABLE).where(
            GEMS_COMPONENT_PROPERTIES_TABLE.c.study_data_id == study_data_id
        )
        properties_rows = session.execute(properties_stmt).fetchall()
        component_properties: dict[str, DbRows] = {}
        for property_row in properties_rows:
            component_properties.setdefault(property_row.component_id, []).append(
                {
                    "id": property_row.property_id,
                    "value": property_row.value,
                }
            )
        return component_properties

    def _get_connections(self) -> List[GemsComponentConnection]:
        study_data_id = self._study_data_id
        session = self._db_session

        connections_stmt = select(GEMS_COMPONENT_CONNECTIONS_TABLE).where(
            GEMS_COMPONENT_CONNECTIONS_TABLE.c.study_data_id == study_data_id
        )
        connections_rows = session.execute(connections_stmt).fetchall()
        connections: List[GemsComponentConnection] = []
        for connection_row in connections_rows:
            connections.append(
                GemsComponentConnection(
                    component1=connection_row.component1,
                    component2=connection_row.component2,
                    port1=connection_row.port1,
                    port2=connection_row.port2,
                )
            )
        return connections

    def _get_area_connections(self) -> List[GemsAreaConnection]:
        table = GEMS_AREA_CONNECTIONS_TABLE
        stmt = select(table.c.component_id, table.c.port_id, table.c.area_id).where(
            table.c.study_data_id == self._study_data_id
        )
        return [
            GemsAreaConnection.model_validate({"component": row.component_id, "port": row.port_id, "area": row.area_id})
            for row in self._db_session.execute(stmt)
        ]

    def _get_thermal_capacity_connections(self) -> List[GemsThermalCapacityConnection]:
        table = GEMS_THERMAL_CAPACITY_CONNECTIONS_TABLE
        stmt = select(table.c.component_id, table.c.port_id, table.c.area_id, table.c.cluster_id).where(
            table.c.study_data_id == self._study_data_id
        )
        return [
            GemsThermalCapacityConnection.model_validate(
                {
                    "component": row.component_id,
                    "port": row.port_id,
                    "thermal_component": {"area": row.area_id, "cluster_id": row.cluster_id},
                }
            )
            for row in self._db_session.execute(stmt)
        ]

    @override
    def save_system(self, system: GemsSystem) -> None:
        study_data_id = self._study_data_id
        session = self._db_session

        row = self._get_system_row_if_exists()
        if row:
            raise GemsSystemAlreadyExists(f"A system file already exists for study {self._study_id}")

        metadata_values = {
            "study_data_id": study_data_id,
            "system_id": system.id,
            "description": system.description,
        }

        session.execute(insert(GEMS_SYSTEM_METADATA_TABLE), metadata_values)

        try:
            self.save_components(system.components)
            self._save_connections(system.connections)
            self._save_area_connections(system.area_connections)
            self._save_thermal_capacity_connections(system.thermal_capacity_connections)
        except Exception as e:
            session.rollback()
            raise e

    @override
    def save_components(self, components: List[GemsComponent]) -> None:
        """
        Saves the components and their parameters and properties in the database.
        Components given as input must have their time and scenario-dependent parameters filled with matrix ids.
        """
        study_data_id = self._study_data_id
        session = self._db_session

        if not self._get_system_row_if_exists():
            raise GemsSystemNotFound(f"No system configuration found for study {study_data_id}")

        component_values = self._build_component_rows(components)
        parameter_values = self._build_parameter_rows(components)
        property_values = self._build_properties_rows(components)

        # Clean all existing data regarding components
        session.execute(delete(GEMS_COMPONENTS_TABLE).where(GEMS_COMPONENTS_TABLE.c.study_data_id == study_data_id))

        if component_values:
            try:
                session.execute(insert(GEMS_COMPONENTS_TABLE), component_values)
            except IntegrityError as e:
                session.rollback()
                raise GemsInvalidComponents("Could not save components, the table is not filled as it should") from e
        if parameter_values:
            try:
                session.execute(insert(GEMS_COMPONENT_PARAMETERS_TABLE), parameter_values)
            except IntegrityError as e:
                session.rollback()
                raise GemsInvalidComponents(
                    "Could not save components parameters, the table is not filled as it should"
                ) from e

        if property_values:
            try:
                session.execute(insert(GEMS_COMPONENT_PROPERTIES_TABLE), property_values)
            except IntegrityError as e:
                session.rollback()
                raise GemsInvalidComponents(
                    "Could not save components properties, the table is not filled as it should"
                ) from e

        session.commit()

    def _build_component_rows(self, components: List[GemsComponent]) -> DbRows:
        """
        Builds the rows to insert in `GEMS_COMPONENTS_TABLE
        """
        study_data_id = self._study_data_id

        component_values = []

        for component in components:
            library_id, model_id = split_library_and_model_id(component.model)

            component_values.append(
                {
                    "study_data_id": study_data_id,
                    "library_id": library_id,
                    "component_id": component.id,
                    "model_id": model_id,
                    "scenario_group": component.scenario_group,
                    "integer_strategy": component.integer_strategy.model_dump_json(exclude_none=True)
                    if component.integer_strategy
                    else None,
                }
            )

        return component_values

    def _build_properties_rows(self, components: List[GemsComponent]) -> DbRows:
        """
        Builds the rows to insert in `GEMS_COMPONENT_PROPERTIES_TABLE`
        """
        study_data_id = self._study_data_id

        property_values = []

        for component in components:
            for prop in component.properties or []:
                property_values.append(
                    {
                        "study_data_id": study_data_id,
                        "component_id": component.id,
                        "property_id": prop.id,
                        "value": prop.value,
                    }
                )

        return property_values

    def _build_parameter_rows(self, components: List[GemsComponent]) -> DbRows:
        """
        Builds the rows to insert in `GEMS_COMPONENT_PARAMETERS_TABLE`.
        """
        study_data_id = self._study_data_id
        parameter_rows: DbRows = []

        for component in components:
            for parameter in component.parameters or []:
                row = {
                    "study_data_id": study_data_id,
                    "component_id": component.id,
                    "parameter_id": parameter.id,
                    "time_dependent": parameter.time_dependent,
                    "scenario_dependent": parameter.scenario_dependent,
                    "value": None,
                    "matrix_id": None,
                }
                if parameter.is_dataseries():
                    row["matrix_id"] = parameter.get_value_as_str()
                else:
                    row["value"] = parameter.get_value_as_float()
                parameter_rows.append(row)

        return parameter_rows

    def _save_area_connections(self, connections: List[GemsAreaConnection]) -> None:
        if not connections:
            return

        study_data_id = self._study_data_id
        session = self._db_session

        rows = []
        for connection in connections:
            rows.append(
                {
                    "study_data_id": study_data_id,
                    "component_id": connection.component,
                    "port_id": connection.port,
                    "area_id": connection.area,
                }
            )

        try:
            session.execute(insert(GEMS_AREA_CONNECTIONS_TABLE), rows)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            self._raise_the_right_area_connection_exception(connections, e)

    def _save_thermal_capacity_connections(self, connections: List[GemsThermalCapacityConnection]) -> None:
        if not connections:
            return

        study_data_id = self._study_data_id
        session = self._db_session

        rows = []
        for connection in connections:
            rows.append(
                {
                    "study_data_id": study_data_id,
                    "component_id": connection.component,
                    "port_id": connection.port,
                    "area_id": connection.thermal_component.area,
                    "cluster_id": connection.thermal_component.cluster_id,
                }
            )

        try:
            session.execute(insert(GEMS_THERMAL_CAPACITY_CONNECTIONS_TABLE), rows)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            self._raise_the_right_thermal_capacity_connection_exception(connections, e)

    def _check_legacy_connections_components_and_ports(
        self,
        section: str,
        connections: Sequence[GemsAreaConnection | GemsThermalCapacityConnection],
        e: IntegrityError,
    ) -> None:
        component_ids = set(self._get_components_library_and_model())
        try:
            _check_legacy_connections(section, connections, component_ids)
        except GemsInvalidConnection as error:
            raise error from e

    def _raise_the_right_area_connection_exception(
        self, connections: List[GemsAreaConnection], e: IntegrityError
    ) -> NoReturn:
        self._check_legacy_connections_components_and_ports("area-connections", connections, e)

        area_ids = set(self.get_impl().get_all_area_ids())
        for connection in connections:
            if connection.area not in area_ids:
                raise GemsInvalidConnection(
                    f"Component '{connection.component}' is connected to a non-existing area '{connection.area}'"
                ) from e

        # All components and areas exist and no port is connected twice.
        # It means the DB table is not filled as it should.
        raise ValueError("The area connections table is not filled as it should") from e

    def _raise_the_right_thermal_capacity_connection_exception(
        self, connections: List[GemsThermalCapacityConnection], e: IntegrityError
    ) -> NoReturn:
        self._check_legacy_connections_components_and_ports("thermal-capacity-connections", connections, e)

        table = THERMAL_CLUSTER_TABLE
        stmt = select(table.c.area_id, table.c.thermal_id).where(table.c.study_data_id == self._study_data_id)
        cluster_ids = {(row.area_id, row.thermal_id) for row in self._db_session.execute(stmt)}
        for connection in connections:
            thermal = connection.thermal_component
            if (thermal.area, thermal.cluster_id) not in cluster_ids:
                raise GemsInvalidConnection(
                    f"Component '{connection.component}' is connected to a non-existing thermal cluster"
                    f" '{thermal.cluster_id}' in area '{thermal.area}'"
                ) from e

        # All components and clusters exist and no port is connected twice.
        # It means the DB table is not filled as it should.
        raise ValueError("The thermal capacity connections table is not filled as it should") from e

    @override
    def does_component_parameter_exist(self, component_id: str, parameter_id: str) -> bool:
        parameter_row = self._get_component_parameter_row(component_id, parameter_id)
        return parameter_row is not None

    @override
    def are_parameter_flags_valid(
        self, component_id: str, parameter_id: str, time_dependent: bool, scenario_dependent: bool
    ) -> bool:
        components_library_and_model = self._get_components_library_and_model()
        lib_id, model_id = components_library_and_model[component_id]

        stmt = select(
            GEMS_MODELS_PARAMETERS_TABLE.c.time_dependent, GEMS_MODELS_PARAMETERS_TABLE.c.scenario_dependent
        ).where(
            GEMS_MODELS_PARAMETERS_TABLE.c.library_id == lib_id,
            GEMS_MODELS_PARAMETERS_TABLE.c.model_id == model_id,
            GEMS_MODELS_PARAMETERS_TABLE.c.parameter_id == parameter_id,
        )
        parameter_row = self._db_session.execute(stmt).fetchone()

        if parameter_row is None:
            raise GemsParameterNotFound(f"Parameter '{parameter_id}' not found for component '{component_id}'")

        is_time_dependent_valid = parameter_row.time_dependent or not time_dependent
        is_scenario_dependent_valid = parameter_row.scenario_dependent or not scenario_dependent

        return is_time_dependent_valid and is_scenario_dependent_valid

    def _get_component_parameter_row(self, component_id: str, parameter_id: str) -> Row[tuple[Any]] | None:
        study_data_id = self._study_data_id
        session = self._db_session

        stmt = select(GEMS_COMPONENT_PARAMETERS_TABLE).where(
            GEMS_COMPONENT_PARAMETERS_TABLE.c.study_data_id == study_data_id,
            GEMS_COMPONENT_PARAMETERS_TABLE.c.component_id == component_id,
            GEMS_COMPONENT_PARAMETERS_TABLE.c.parameter_id == parameter_id,
        )
        parameter_row = session.execute(stmt).fetchone()
        return parameter_row

    @override
    def get_parameter_series(self, component_id: str, parameter_id: str) -> DataFrame:
        parameter_row = self._get_component_parameter_row(component_id, parameter_id)
        if parameter_row is None:
            raise GemsParameterNotFound(f"Parameter '{parameter_id}' not found for component '{component_id}'")
        if parameter_row.matrix_id is None:
            raise GemsParameterValueIsConstantButShouldNotBe(parameter_id, parameter_row.value)

        matrix_service = self.get_impl().matrix_service
        return matrix_service.get(parameter_row.matrix_id)

    @override
    def set_parameter_series(
        self,
        component_id: str,
        parameter_id: str,
        time_dependent: bool,
        scenario_dependent: bool,
        matrix_id: str,
    ) -> None:
        study_data_id = self._study_data_id
        session = self._db_session

        update_stmt = (
            update(GEMS_COMPONENT_PARAMETERS_TABLE)
            .where(
                GEMS_COMPONENT_PARAMETERS_TABLE.c.study_data_id == study_data_id,
                GEMS_COMPONENT_PARAMETERS_TABLE.c.component_id == component_id,
                GEMS_COMPONENT_PARAMETERS_TABLE.c.parameter_id == parameter_id,
            )
            .values(
                time_dependent=time_dependent,
                scenario_dependent=scenario_dependent,
                matrix_id=matrix_id,
                value=None,
            )
        )
        try:
            result = session.execute(update_stmt)
            assert isinstance(result, CursorResult)
            if result.rowcount == 0:
                # Means the Update had no effect, so the parameter did not exist
                raise GemsParameterNotFound(f"Parameter '{parameter_id}' not found for component '{component_id}'")

        except IntegrityError as e:
            session.rollback()
            raise GemsInvalidParameterValue(
                f"Parameter '{parameter_id}' must be time- and/or scenario-dependent to hold a matrix value"
            ) from e
        session.commit()

    def _get_components_library_and_model(self) -> dict[str, tuple[str, str]]:
        study_data_id = self._study_data_id
        session = self._db_session

        stmt = select(
            GEMS_COMPONENTS_TABLE.c.component_id, GEMS_COMPONENTS_TABLE.c.library_id, GEMS_COMPONENTS_TABLE.c.model_id
        ).where(GEMS_COMPONENTS_TABLE.c.study_data_id == study_data_id)
        return {row.component_id: (row.library_id, row.model_id) for row in session.execute(stmt).fetchall()}

    def _check_ports_exist_in_models(
        self,
        components_library_and_model: dict[str, tuple[str, str]],
        connections: list[GemsComponentConnection],
        exc: IntegrityError,
    ) -> None:
        session = self._db_session
        study_data_id = self._study_data_id

        valid_ports_stmt = select(
            GEMS_MODELS_PORTS_TABLE.c.library_id, GEMS_MODELS_PORTS_TABLE.c.model_id, GEMS_MODELS_PORTS_TABLE.c.port_id
        ).where(GEMS_MODELS_PORTS_TABLE.c.study_data_id == study_data_id)
        valid_ports = {
            (row.library_id, row.model_id, row.port_id) for row in session.execute(valid_ports_stmt).fetchall()
        }

        for connection in connections:
            for component_id, port_id in (
                (connection.component1, connection.port1),
                (connection.component2, connection.port2),
            ):
                library_id, model_id = components_library_and_model[component_id]
                if (library_id, model_id, port_id) not in valid_ports:
                    raise GemsInvalidConnection(
                        f"Component '{component_id}' does not have a port named '{port_id}'"
                    ) from exc

    def _save_connections(self, connections: List[GemsComponentConnection]) -> None:

        if not connections:
            return

        study_data_id = self._study_data_id
        session = self._db_session

        if not self._get_system_row_if_exists():
            raise GemsSystemNotFound(f"No system configuration found for study {study_data_id}")

        rows = []
        for connection in connections:
            rows.append(
                {
                    "study_data_id": study_data_id,
                    "component1": connection.component1,
                    "component2": connection.component2,
                    "port1": connection.port1,
                    "port2": connection.port2,
                }
            )

        try:
            session.execute(insert(GEMS_COMPONENT_CONNECTIONS_TABLE), rows)
            session.commit()
        except IntegrityError as e:
            session.rollback()
            self._raise_the_right_connection_exception(connections, e)

    def _raise_the_right_connection_exception(
        self,
        connections: list[GemsComponentConnection],
        e: IntegrityError,
    ) -> NoReturn:

        _check_connection_does_not_link_port_component_to_itself(connections)
        # GEMS tolerates exact duplicates (same component1/component2/port1/port2) inside a system.yml file,
        # so we have to check that the connections are not duplicated.
        _check_no_duplicated_connections(connections)

        components_library_and_model = self._get_components_library_and_model()
        _check_components_exist(components_library_and_model, connections)
        self._check_ports_exist_in_models(components_library_and_model, connections, e)

        # All components and ports exist and no self-connection was found.
        # It means the DB table is not filled as it should.
        raise ValueError("The connections table is not filled as it should") from e

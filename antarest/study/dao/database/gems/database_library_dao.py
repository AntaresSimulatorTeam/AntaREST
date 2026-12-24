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
from typing import Any, Callable, Mapping, NamedTuple, NoReturn

from sqlalchemy import Table, bindparam, delete, insert, select, update
from sqlalchemy.exc import IntegrityError
from typing_extensions import override

from antarest.core.exceptions import (
    GemsLibraryAlreadyExists,
    GemsTaxonomyCategoryNotFound,
    GemsTaxonomyNotFound,
)
from antarest.study.business.model.gems.library import GemsLibrary, GemsModel
from antarest.study.dao.api.gems_library_dao import GemsLibraryDao
from antarest.study.dao.database.dao_context import DatabaseDaoBase
from antarest.study.dao.database.models.gems.library import (
    GEMS_LIBRARY_METADATA_TABLE,
    GEMS_MODELS_CONSTRAINTS_TABLE,
    GEMS_MODELS_OBJECTIVE_CONTRIBUTIONS_TABLE,
    GEMS_MODELS_PARAMETERS_TABLE,
    GEMS_MODELS_PORTS_TABLE,
    GEMS_MODELS_TABLE,
    GEMS_MODELS_VARIABLES_TABLE,
    GEMS_PORT_TYPES_TABLE,
)
from antarest.study.dao.database.models.gems.taxonomy import GEMS_TAXONOMY_CATEGORIES_TABLE


class _ChildTable(NamedTuple):
    """A table holding rows depending on a model, and the name of the column identifying a row inside a model."""

    table: Table
    key: str


_PORTS = _ChildTable(GEMS_MODELS_PORTS_TABLE, "port_id")
_PARAMETERS = _ChildTable(GEMS_MODELS_PARAMETERS_TABLE, "parameter_id")
_VARIABLES = _ChildTable(GEMS_MODELS_VARIABLES_TABLE, "id")
_CONSTRAINTS = _ChildTable(GEMS_MODELS_CONSTRAINTS_TABLE, "id")
_OBJECTIVE_CONTRIBUTIONS = _ChildTable(GEMS_MODELS_OBJECTIVE_CONTRIBUTIONS_TABLE, "id")
_CHILD_TABLES = (_PORTS, _PARAMETERS, _VARIABLES, _CONSTRAINTS, _OBJECTIVE_CONTRIBUTIONS)

_MODEL_KEYS = ("study_data_id", "library_id", "id")
_CHILD_ROW_KEYS = ("study_data_id", "library_id", "model_id")


def _has_changed(existing: Mapping[Any, Any], wanted: Mapping[str, Any], columns: list[str]) -> bool:
    return any(str(existing[column]) != str(wanted[column]) for column in columns)


class DatabaseGemsLibraryDao(GemsLibraryDao, DatabaseDaoBase):
    """Database implementation of GemsLibraryDao"""

    @override
    def get_library(self) -> GemsLibrary | None:
        study_data_id = self._study_data_id
        session = self._db_session

        # Library metadata
        stmt = select(GEMS_LIBRARY_METADATA_TABLE).where(GEMS_LIBRARY_METADATA_TABLE.c.study_data_id == study_data_id)

        metadata_row = session.execute(stmt).fetchone()
        if not metadata_row:
            # No library found, as it is not mandatory to have a library, we simply return None.
            return None

        # Port Types
        port_types_stmt = select(GEMS_PORT_TYPES_TABLE).where(GEMS_PORT_TYPES_TABLE.c.study_data_id == study_data_id)
        port_types = []
        for port_type_row in session.execute(port_types_stmt).fetchall():
            port_type = {
                "id": port_type_row.id,
                "description": port_type_row.description,
                "fields": json.loads(port_type_row.fields),
            }
            if port_type_row.area_connection is not None:
                port_type["area_connection"] = json.loads(port_type_row.area_connection)
            if port_type_row.thermal_capacity_connection is not None:
                port_type["thermal_capacity_connection"] = json.loads(port_type_row.thermal_capacity_connection)
            port_types.append(port_type)

        # Models
        ## Ports
        ports_table = GEMS_MODELS_PORTS_TABLE
        model_ports_stmt = select(ports_table).where(ports_table.c.study_data_id == study_data_id)
        model_ports_rows = session.execute(model_ports_stmt).fetchall()
        model_ports: dict[str, list[dict[str, str]]] = {}
        for model_ports_row in model_ports_rows:
            model_ports.setdefault(model_ports_row.model_id, []).append(
                {
                    "id": model_ports_row.port_id,
                    "type": model_ports_row.type,
                }
            )

        ## Parameters
        parameters_table = GEMS_MODELS_PARAMETERS_TABLE
        model_parameters_stmt = select(parameters_table).where(parameters_table.c.study_data_id == study_data_id)
        model_parameters_rows = session.execute(model_parameters_stmt).fetchall()
        model_parameters: dict[str, list[dict[str, Any]]] = {}
        for model_parameters_row in model_parameters_rows:
            model_parameters.setdefault(model_parameters_row.model_id, []).append(
                {
                    "id": model_parameters_row.parameter_id,
                    "time_dependent": model_parameters_row.time_dependent,
                    "scenario_dependent": model_parameters_row.scenario_dependent,
                }
            )

        # Variables
        variables_table = GEMS_MODELS_VARIABLES_TABLE
        model_variables_stmt = select(variables_table).where(variables_table.c.study_data_id == study_data_id)
        model_variables_rows = session.execute(model_variables_stmt).fetchall()
        model_variables: dict[str, list[dict[str, Any]]] = {}
        for model_variables_row in model_variables_rows:
            model_variables.setdefault(model_variables_row.model_id, []).append(
                {
                    "id": model_variables_row.id,
                    "variable_type": model_variables_row.variable_type,
                    "lower_bound": model_variables_row.lower_bound,
                    "upper_bound": model_variables_row.upper_bound,
                }
            )

        ## Constraints and Objective contributions
        model_constraints: dict[str, list[dict[str, Any]]] = {}
        model_objective_contributions: dict[str, list[dict[str, Any]]] = {}
        for table, mapping in [
            (GEMS_MODELS_CONSTRAINTS_TABLE, model_constraints),
            (GEMS_MODELS_OBJECTIVE_CONTRIBUTIONS_TABLE, model_objective_contributions),
        ]:
            stmt = select(table).where(table.c.study_data_id == study_data_id)
            rows = session.execute(stmt).fetchall()
            for row in rows:
                mapping.setdefault(row.model_id, []).append({"id": row.id, "expression": row.expression})

        ## Other data
        models_stmt = select(GEMS_MODELS_TABLE).where(GEMS_MODELS_TABLE.c.study_data_id == study_data_id)
        models = []
        for model_row in session.execute(models_stmt).fetchall():
            models.append(
                {
                    "id": model_row.id,
                    "description": model_row.description,
                    "taxonomy_category": model_row.taxonomy_category,
                    "properties": json.loads(model_row.properties) if model_row.properties is not None else [],
                    "ports": model_ports.get(model_row.id, []),
                    "parameters": model_parameters.get(model_row.id, []),
                    "constraints": model_constraints.get(model_row.id, []),
                    "objective_contributions": model_objective_contributions.get(model_row.id, []),
                    "variables": model_variables.get(model_row.id, []),
                    # These fields were dumped as is, we simply reload them.
                    "binding_constraints": json.loads(model_row.binding_constraints),
                    "extra_outputs": json.loads(model_row.extra_outputs),
                    "port_field_definitions": json.loads(model_row.port_field_definitions),
                }
            )

        # Full library
        return GemsLibrary.model_validate(
            {
                "id": metadata_row.id,
                "description": metadata_row.description,
                "version": metadata_row.version,
                "taxonomy": metadata_row.taxonomy,
                "port_types": port_types,
                "models": models,
            }
        )

    @override
    def save_library(self, library: GemsLibrary) -> None:
        study_data_id = self._study_data_id
        session = self._db_session

        stmt = select(GEMS_LIBRARY_METADATA_TABLE).where(GEMS_LIBRARY_METADATA_TABLE.c.study_data_id == study_data_id)

        row = session.execute(stmt).fetchone()
        if row:
            raise GemsLibraryAlreadyExists(f"A library already exists for study {self._study_id}")

        metadata_values = {
            "study_data_id": study_data_id,
            "id": library.id,
            "description": library.description,
            "version": library.version,
            "taxonomy": library.taxonomy,
        }
        try:
            session.execute(insert(GEMS_LIBRARY_METADATA_TABLE), metadata_values)
        except IntegrityError as e:
            session.rollback()
            raise GemsTaxonomyNotFound(library.taxonomy, library.id, self._study_id) from e

        port_type_values = [
            {
                "study_data_id": study_data_id,
                "library_id": library.id,
                "id": port_type.id,
                "description": port_type.description,
                "fields": json.dumps([field.model_dump() for field in port_type.fields]),
                "area_connection": port_type.area_connection.model_dump_json(exclude_none=True)
                if port_type.area_connection
                else None,
                "thermal_capacity_connection": port_type.thermal_capacity_connection.model_dump_json()
                if port_type.thermal_capacity_connection
                else None,
            }
            for port_type in library.port_types
        ]
        if port_type_values:
            session.execute(insert(GEMS_PORT_TYPES_TABLE), port_type_values)

        self._insert_models(library.id, library.models)

        session.commit()

    def _model_row(self, library_id: str, model: GemsModel) -> dict[str, Any]:
        model_dump = model.model_dump(mode="json")
        return {
            "id": model.id,
            "description": model.description,
            "taxonomy_category": model.taxonomy_category,
            "properties": json.dumps(model_dump["properties"]),
            "study_data_id": self._study_data_id,
            "library_id": library_id,
            # These fields are dumped as is as we do not care about them for the moment.
            "binding_constraints": json.dumps(model_dump["binding_constraints"]),
            "extra_outputs": json.dumps(model_dump["extra_outputs"]),
            "port_field_definitions": json.dumps(model_dump["port_field_definitions"]),
        }

    def _child_rows(self, library_id: str, model: GemsModel) -> dict[_ChildTable, list[dict[str, Any]]]:
        """Builds the rows of every table depending on the given model, indexed by table."""

        def rows(items: list[Any], dump: Callable[[Any], dict[str, Any]]) -> list[dict[str, Any]]:
            return [
                {"study_data_id": self._study_data_id, "library_id": library_id, "model_id": model.id, **dump(item)}
                for item in items
            ]

        def dump_all(item: Any) -> dict[str, Any]:
            return dict(item.model_dump(mode="json"))

        return {
            _PORTS: rows(model.ports, lambda p: {"port_id": p.id, "type": p.type}),
            _PARAMETERS: rows(
                model.parameters,
                lambda p: {
                    "parameter_id": p.id,
                    "time_dependent": p.time_dependent,
                    "scenario_dependent": p.scenario_dependent,
                },
            ),
            _VARIABLES: rows(model.variables, dump_all),
            _CONSTRAINTS: rows(model.constraints, dump_all),
            _OBJECTIVE_CONTRIBUTIONS: rows(model.objective_contributions, dump_all),
        }

    def _check_taxonomy_categories_exist(self, models: list[GemsModel], cause: IntegrityError) -> NoReturn:
        """Called after a failed write on the models table to report a missing taxonomy category."""
        categories = GEMS_TAXONOMY_CATEGORIES_TABLE
        stmt = select(categories.c.id).where(categories.c.study_data_id == self._study_data_id)
        category_ids = set(self._db_session.scalars(stmt))
        for model in models:
            if model.taxonomy_category not in category_ids:
                raise GemsTaxonomyCategoryNotFound(model.taxonomy_category, model.id, self._study_id) from cause
        raise cause

    def _insert_models(self, library_id: str, models: list[GemsModel]) -> None:
        session = self._db_session
        if not models:
            return

        try:
            session.execute(insert(GEMS_MODELS_TABLE), [self._model_row(library_id, m) for m in models])
        except IntegrityError as e:
            session.rollback()
            self._check_taxonomy_categories_exist(models, e)

        values: dict[_ChildTable, list[dict[str, Any]]] = {child_table: [] for child_table in _CHILD_TABLES}
        for model in models:
            for child_table, rows in self._child_rows(library_id, model).items():
                values[child_table] += rows
        for child_table, rows in values.items():
            if rows:
                session.execute(insert(child_table.table), rows)

    @override
    def save_model(self, library_id: str, model: GemsModel) -> None:
        """
        Inserts the model, or updates it in place if it already exists. When updating, rows that are kept are
        updated, new ones inserted and only the ones that were removed from the model are deleted.
        """
        session = self._db_session
        models_table = GEMS_MODELS_TABLE
        model_filter = (
            models_table.c.study_data_id == self._study_data_id,
            models_table.c.library_id == library_id,
            models_table.c.id == model.id,
        )

        if session.execute(select(models_table.c.id).where(*model_filter)).first() is None:
            self._insert_models(library_id, [model])
        else:
            model_row = self._model_row(library_id, model)
            try:
                session.execute(
                    update(models_table)
                    .where(*model_filter)
                    .values({k: v for k, v in model_row.items() if k not in _MODEL_KEYS})
                )
            except IntegrityError as e:
                session.rollback()
                self._check_taxonomy_categories_exist([model], e)
            for child_table, rows in self._child_rows(library_id, model).items():
                self._sync_child_rows(child_table, library_id, model.id, rows)

        session.commit()

    def _sync_child_rows(
        self, child_table: _ChildTable, library_id: str, model_id: str, rows: list[dict[str, Any]]
    ) -> None:
        """Brings the rows of a model in the given table to the wanted state, only writing what differs."""
        session = self._db_session
        table, key = child_table.table, child_table.key
        model_filter = (
            table.c.study_data_id == self._study_data_id,
            table.c.library_id == library_id,
            table.c.model_id == model_id,
        )

        existing = {row[key]: row for row in session.execute(select(table).where(*model_filter)).mappings()}
        wanted = {row[key]: row for row in rows}

        removed_keys = existing.keys() - wanted.keys()
        if removed_keys:
            session.execute(delete(table).where(*model_filter, table.c[key].in_(removed_keys)))

        new_rows = [row for row_key, row in wanted.items() if row_key not in existing]
        if new_rows:
            session.execute(insert(table), new_rows)

        value_columns = [column for column in rows[0] if column not in (*_CHILD_ROW_KEYS, key)] if rows else []
        changed_rows = [
            row
            for row_key, row in wanted.items()
            if row_key in existing and _has_changed(existing[row_key], row, value_columns)
        ]
        if changed_rows:
            # `new_` prefix because bind parameters cannot be named like the updated columns
            statement = (
                update(table)
                .where(*model_filter, table.c[key] == bindparam("row_key"))
                .values({column: bindparam(f"new_{column}") for column in value_columns})
            )
            session.execute(
                statement,
                [
                    {"row_key": row[key], **{f"new_{column}": row[column] for column in value_columns}}
                    for row in changed_rows
                ],
            )

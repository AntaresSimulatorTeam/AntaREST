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
from typing import Any, NamedTuple

from sqlalchemy import Row, Table, delete, insert, select
from sqlalchemy.orm import Session
from typing_extensions import override

from antarest.core.serde.json import from_json, to_json_string
from antarest.dbmodel import get_row_representation_as_dict
from antarest.study.business.model.gems.optim_config import GemsOptimConfig, GemsOptimConfigModel
from antarest.study.business.model.gems.system import ModelId, split_library_and_model_id
from antarest.study.dao.api.gems_optim_config_dao import GemsOptimConfigDao
from antarest.study.dao.database.dao_context import DatabaseDaoBase
from antarest.study.dao.database.models.gems.optim_config import (
    GEMS_OPTIM_CONFIG_HEURISTICS_TABLE,
    GEMS_OPTIM_CONFIG_MD_CONSTRAINTS_TABLE,
    GEMS_OPTIM_CONFIG_MD_OBJECTIVE_CONTRIBUTIONS_TABLE,
    GEMS_OPTIM_CONFIG_MD_VARIABLES_TABLE,
    GEMS_OPTIM_CONFIG_OOB_PROCESSING_TABLE,
    GEMS_OPTIM_CONFIG_TABLE,
)


class _ModelDecompositionMapping(NamedTuple):
    pydantic_attribute: str
    db_table: Table
    db_column_name: str


def _build_decomposition_list() -> list[_ModelDecompositionMapping]:
    return [
        _ModelDecompositionMapping("variables", GEMS_OPTIM_CONFIG_MD_VARIABLES_TABLE, "variable_id"),
        _ModelDecompositionMapping("constraints", GEMS_OPTIM_CONFIG_MD_CONSTRAINTS_TABLE, "constraint_id"),
        _ModelDecompositionMapping(
            "objective_contributions",
            GEMS_OPTIM_CONFIG_MD_OBJECTIVE_CONTRIBUTIONS_TABLE,
            "objective_contribution_id",
        ),
    ]


def _fetch_rows(session: Session, table: Table, study_data_id: int) -> Any:
    return session.execute(select(table).where(table.c.study_data_id == study_data_id)).fetchall()


def _insert_rows(session: Session, table: Table, values: list[dict[str, Any]]) -> None:
    if not values:
        return
    try:
        session.execute(insert(table), values)
    except Exception:
        session.rollback()
        raise


def _base_model_row(study_data_id: int, model: GemsOptimConfigModel) -> dict[str, Any]:
    library_id, model_id = split_library_and_model_id(model.id)
    return {"study_data_id": study_data_id, "library_id": library_id, "model_id": model_id}


def _save_models(study_data_id: int, session: Session, models: list[GemsOptimConfigModel]) -> None:
    if not models:
        return

    heuristic_rows = [
        {**_base_model_row(study_data_id, model), "data": to_json_string(model.heuristics)}
        for model in models
        if model.heuristics
    ]
    _insert_rows(session, GEMS_OPTIM_CONFIG_HEURISTICS_TABLE, heuristic_rows)

    oob_processing_rows: list[dict[str, Any]] = []
    for model in models:
        oob = model.out_of_bounds_processing
        if not oob or not oob.constraints:
            continue
        base_row = _base_model_row(study_data_id, model)
        oob_processing_rows.extend({**base_row, "constraint_id": c.id, "mode": c.mode} for c in oob.constraints)
    _insert_rows(session, GEMS_OPTIM_CONFIG_OOB_PROCESSING_TABLE, oob_processing_rows)

    for decomposition in _build_decomposition_list():
        decomposition_rows: list[dict[str, Any]] = []
        for model in models:
            if not model.model_decomposition:
                continue
            base_row = _base_model_row(study_data_id, model)
            decomposition_rows.extend(
                {**base_row, decomposition.db_column_name: item.id, "location": item.location}
                for item in getattr(model.model_decomposition, decomposition.pydantic_attribute)
            )

        _insert_rows(session, decomposition.db_table, decomposition_rows)


def _build_model_id(db_row: Row[Any]) -> ModelId:
    return f"{db_row.library_id}.{db_row.model_id}"


class DatabaseGemsOptimConfigDao(GemsOptimConfigDao, DatabaseDaoBase):
    """Database implementation of GemsOptimConfigDao"""

    @override
    def get_optim_config(self) -> GemsOptimConfig | None:
        study_data_id = self._study_data_id
        session = self._db_session

        table = GEMS_OPTIM_CONFIG_TABLE
        config_row = session.execute(select(table).where(table.c.study_data_id == study_data_id)).fetchone()
        if not config_row:
            return None

        optim_config_data = get_row_representation_as_dict(config_row)
        del optim_config_data["study_data_id"]
        optim_config_data = {k: from_json(v) if v is not None else None for k, v in optim_config_data.items()}

        # Models part
        heuristic_rows = _fetch_rows(session, GEMS_OPTIM_CONFIG_HEURISTICS_TABLE, study_data_id)
        model_heuristics = {_build_model_id(row): from_json(row.data) for row in heuristic_rows}
        model_oobs: dict[ModelId, list[dict[str, Any]]] = {}
        for row in _fetch_rows(session, GEMS_OPTIM_CONFIG_OOB_PROCESSING_TABLE, study_data_id):
            model_oobs.setdefault(_build_model_id(row), []).append({"id": row.constraint_id, "mode": row.mode})

        decompositions = {}
        for decomposition in _build_decomposition_list():
            result: dict[ModelId, list[dict[str, Any]]] = {}
            for row in _fetch_rows(session, decomposition.db_table, study_data_id):
                result.setdefault(_build_model_id(row), []).append(
                    {"id": getattr(row, decomposition.db_column_name), "location": row.location}
                )
            decompositions[decomposition.pydantic_attribute] = result

        model_ids = set(model_heuristics) | set(model_oobs)
        for values in decompositions.values():
            model_ids |= set(values)

        model_args = []
        for model_id in model_ids:
            args: dict[str, Any] = {"id": model_id}
            if constraints := model_oobs.get(model_id):
                args["out_of_bounds_processing"] = {"constraints": constraints}
            if heuristics := model_heuristics.get(model_id):
                args["heuristics"] = heuristics
            model_decomposition = {attr: values.get(model_id, []) for attr, values in decompositions.items()}
            if any(model_decomposition.values()):
                args["model_decomposition"] = model_decomposition
            model_args.append(args)

        # Build final class
        return GemsOptimConfig.model_validate({"models": model_args, **optim_config_data})

    @override
    def save_optim_config(self, optim_config: GemsOptimConfig) -> None:
        study_data_id = self._study_data_id
        session = self._db_session

        # The configuration is replaced as a whole
        session.execute(delete(GEMS_OPTIM_CONFIG_TABLE).where(GEMS_OPTIM_CONFIG_TABLE.c.study_data_id == study_data_id))

        optim_config_values: dict[str, Any] = {"study_data_id": study_data_id}
        for parameter in ["time_scope", "scenario_scope", "solver_options", "resolution"]:
            if value := getattr(optim_config, parameter):
                optim_config_values[parameter] = value.model_dump_json(exclude_none=True)
            else:
                optim_config_values[parameter] = None

        session.execute(insert(GEMS_OPTIM_CONFIG_TABLE), optim_config_values)

        # Models part
        _save_models(study_data_id, session, optim_config.models)

        session.commit()

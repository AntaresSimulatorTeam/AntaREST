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
from sqlalchemy import Boolean, Column, ForeignKeyConstraint, String, Table

from antarest.core.utils.sql_utils import enum_col
from antarest.dbmodel import Base
from antarest.study.business.model.gems.library import VariableType
from antarest.study.dao.database.models import study_data_id_col

metadata = Base.metadata

GEMS_LIBRARY_METADATA_TABLE = Table(
    "gems_library_metadata",
    metadata,
    study_data_id_col(),
    Column("id", String(255), primary_key=True),
    Column("description", String(), nullable=True),
    Column("version", String(36), nullable=True),
    Column("taxonomy", String(255), nullable=False),
    ForeignKeyConstraint(["study_data_id"], ["study_data.study_data_id"], ondelete="CASCADE"),
    ForeignKeyConstraint(
        ["study_data_id", "taxonomy"],
        ["gems_taxonomy_metadata.study_data_id", "gems_taxonomy_metadata.id"],
        ondelete="CASCADE",
    ),
)

GEMS_PORT_TYPES_TABLE = Table(
    "gems_port_types",
    metadata,
    study_data_id_col(),
    Column("id", String(255), primary_key=True),
    Column("library_id", String(255), primary_key=True),
    Column("description", String(), nullable=True),
    Column("fields", String(), nullable=False),
    Column("area_connection", String(), nullable=True),
    Column("thermal_capacity_connection", String(), nullable=True),
    ForeignKeyConstraint(
        ["study_data_id", "library_id"],
        ["gems_library_metadata.study_data_id", "gems_library_metadata.id"],
        ondelete="CASCADE",
    ),
)

GEMS_MODELS_TABLE = Table(
    "gems_models",
    metadata,
    study_data_id_col(),
    Column("id", String(255), primary_key=True),
    Column("library_id", String(255), primary_key=True),
    Column("description", String(), nullable=True),
    Column("taxonomy_category", String(), nullable=False),
    Column("properties", String(), nullable=True),
    Column("binding_constraints", String(), nullable=False),
    Column("extra_outputs", String(), nullable=False),
    Column("port_field_definitions", String(), nullable=False),
    ForeignKeyConstraint(
        ["study_data_id", "library_id"],
        ["gems_library_metadata.study_data_id", "gems_library_metadata.id"],
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["study_data_id", "taxonomy_category"],
        ["gems_taxonomy_categories.study_data_id", "gems_taxonomy_categories.id"],
        ondelete="CASCADE",
    ),
)

GEMS_MODELS_PORTS_TABLE = Table(
    "gems_models_ports",
    metadata,
    study_data_id_col(),
    Column("library_id", String(255), primary_key=True),
    Column("model_id", String(255), primary_key=True),
    Column("port_id", String(255), primary_key=True),
    Column("type", String(), nullable=False),
    ForeignKeyConstraint(
        ["study_data_id", "model_id", "library_id"],
        ["gems_models.study_data_id", "gems_models.id", "gems_models.library_id"],
        ondelete="CASCADE",
    ),
)

GEMS_MODELS_PARAMETERS_TABLE = Table(
    "gems_models_parameters",
    metadata,
    study_data_id_col(),
    Column("library_id", String(255), primary_key=True),
    Column("model_id", String(255), primary_key=True),
    Column("parameter_id", String(255), primary_key=True),
    Column("time_dependent", Boolean(), nullable=False),
    Column("scenario_dependent", Boolean(), nullable=False),
    ForeignKeyConstraint(
        ["study_data_id", "model_id", "library_id"],
        ["gems_models.study_data_id", "gems_models.id", "gems_models.library_id"],
        ondelete="CASCADE",
    ),
)

GEMS_MODELS_VARIABLES_TABLE = Table(
    "gems_models_variables",
    metadata,
    study_data_id_col(),
    Column("library_id", String(255), primary_key=True),
    Column("model_id", String(255), primary_key=True),
    Column("id", String(255), primary_key=True),
    Column("variable_type", enum_col(VariableType, name="variablestype"), nullable=False),
    Column("lower_bound", String(), nullable=True),
    Column("upper_bound", String(), nullable=True),
    ForeignKeyConstraint(
        ["study_data_id", "model_id", "library_id"],
        ["gems_models.study_data_id", "gems_models.id", "gems_models.library_id"],
        ondelete="CASCADE",
    ),
)


GEMS_MODELS_CONSTRAINTS_TABLE = Table(
    "gems_models_constraints",
    metadata,
    study_data_id_col(),
    Column("library_id", String(255), primary_key=True),
    Column("model_id", String(255), primary_key=True),
    Column("id", String(255), primary_key=True),
    Column("expression", String(), nullable=False),
    ForeignKeyConstraint(
        ["study_data_id", "model_id", "library_id"],
        ["gems_models.study_data_id", "gems_models.id", "gems_models.library_id"],
        ondelete="CASCADE",
    ),
)

GEMS_MODELS_OBJECTIVE_CONTRIBUTIONS_TABLE = Table(
    "gems_models_objective_contributions",
    metadata,
    study_data_id_col(),
    Column("library_id", String(255), primary_key=True),
    Column("model_id", String(255), primary_key=True),
    Column("id", String(255), primary_key=True),
    Column("expression", String(), nullable=False),
    ForeignKeyConstraint(
        ["study_data_id", "model_id", "library_id"],
        ["gems_models.study_data_id", "gems_models.id", "gems_models.library_id"],
        ondelete="CASCADE",
    ),
)

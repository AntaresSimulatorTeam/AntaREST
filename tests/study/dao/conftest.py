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
import contextlib
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import Mock

import polars as pl
import pytest
from antares.study.version import StudyVersion
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from antarest.blobstore.service import IBlobService
from antarest.core.utils.polars import read_gems_tsv
from antarest.dbmodel import Base
from antarest.matrixstore.in_memory import InMemorySimpleMatrixService
from antarest.matrixstore.service import ISimpleMatrixService
from antarest.study.business.model.binding_constraint_model import (
    BindingConstraint,
    BindingConstraintOperator,
    ConstraintId,
)
from antarest.study.business.model.config.optimization_config_model import (
    initialize_optimization_preferences_against_version,
)
from antarest.study.business.model.gems.calendar import GemsCalendar
from antarest.study.business.model.gems.catalog import GemsCatalog
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.business.model.gems.scenario_builder import GemsScBuilderMapping, GemsScenarioBuilder
from antarest.study.business.model.gems.system import (
    GemsAreaConnection,
    GemsParameters,
    GemsSystem,
    GemsThermalCapacityConnection,
)
from antarest.study.business.model.gems.taxonomy import GemsTaxonomy
from antarest.study.business.model.link_model import Link
from antarest.study.business.model.renewable_cluster_model import RenewableCluster
from antarest.study.business.model.reserve_definition_model import ReserveDefinition, ReserveType
from antarest.study.business.model.sts_model import STStorage, STStorageAdditionalConstraint, initialize_st_storage
from antarest.study.business.model.thermal_cluster_model import ThermalCluster, initialize_thermal_cluster
from antarest.study.dao.api.study_dao import StudyDao
from antarest.study.dao.database.database_study_dao import DatabaseStudyDao
from antarest.study.dao.file.file_study_gems_calendar_dao import read_gems_calendar
from antarest.study.model import (
    NEW_DEFAULT_STUDY_VERSION,
    STUDY_VERSION_8_8,
    STUDY_VERSION_9_2,
    STUDY_VERSION_9_3,
    STUDY_VERSION_10_2,
    STUDY_VERSION_10_3,
    Study,
)
from antarest.study.storage.rawstudy.model.filesystem.config.gems.catalog import parse_gems_catalog
from antarest.study.storage.rawstudy.model.filesystem.config.gems.library import parse_gems_library
from antarest.study.storage.rawstudy.model.filesystem.config.gems.system import parse_gems_system
from antarest.study.storage.rawstudy.model.filesystem.config.gems.taxonomy import parse_gems_taxonomy
from antarest.study.storage.rawstudy.model.filesystem.factory import StudyFactory
from antarest.study.storage.rawstudy.model.filesystem.yaml_file_node import YAMLReader
from antarest.study.storage.variantstudy.model.command.create_area import CreateArea
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from tests.conftest import build_db_dao, build_filesystem_dao
from tests.study.dao.utils import save_area

ASSETS_PATH = Path(__file__).parent / "assets"
DATA_SERIES_PATH = ASSETS_PATH / "gems" / "data-series"


@pytest.fixture
def gems_catalog() -> GemsCatalog:
    path = Path(__file__).parent / "assets/gems/catalogs/antares_legacy_area_catalog.yml"
    return parse_gems_catalog(YAMLReader().read(path)["catalog"])


@pytest.fixture
def gems_calendar() -> GemsCalendar:
    path = Path(__file__).parent / "assets/gems/calendar/calendar_file.csv"
    return read_gems_calendar(path)


@pytest.fixture
def db_dao(db_session: Session, matrix_service: ISimpleMatrixService) -> DatabaseStudyDao:
    return build_db_dao(db_session, matrix_service, STUDY_VERSION_8_8)


@pytest.fixture
def db_dao_920(db_session: Session, matrix_service: ISimpleMatrixService) -> DatabaseStudyDao:
    return build_db_dao(db_session, matrix_service, STUDY_VERSION_9_2)


@pytest.fixture
def db_dao_930(db_session: Session, matrix_service: ISimpleMatrixService) -> DatabaseStudyDao:
    return build_db_dao(db_session, matrix_service, STUDY_VERSION_9_3)


@pytest.fixture(scope="session")
def db_dao_930_shared() -> DatabaseStudyDao:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    make_session = sessionmaker(bind=engine)
    with contextlib.closing(make_session()) as session:
        return build_db_dao(session, InMemorySimpleMatrixService(), STUDY_VERSION_9_3)


def _build_db_dao_unreleased_version(
    db_session: Session, matrix_service: ISimpleMatrixService, version: StudyVersion
) -> DatabaseStudyDao:
    """Initialize a study at a version with no reference template, built from the default version template."""
    dao = build_db_dao(db_session, matrix_service, NEW_DEFAULT_STUDY_VERSION)
    study = db_session.get(Study, dao.get_study_id())
    assert study is not None
    study.version = str(version)
    db_session.commit()
    # Settings were saved at the default version; replay init so version-specific defaults stick.
    prefs = dao.get_optimization_preferences()
    initialize_optimization_preferences_against_version(prefs, version)
    dao.save_optimization_preferences(prefs)
    return dao


def build_db_dao_10_2(db_session: Session, matrix_service: ISimpleMatrixService) -> DatabaseStudyDao:
    return build_db_dao(db_session, matrix_service, STUDY_VERSION_10_2)


def _build_dao_unreleased_version(
    backend: str,
    version: StudyVersion,
    db_session: Session,
    matrix_service: ISimpleMatrixService,
    command_context: "CommandContext",
    tmp_path: Path,
    study_factory: StudyFactory,
) -> StudyDao:
    # Unreleased versions have no study template on disk — create a default version study and force its version.
    if backend == "db":
        return _build_db_dao_unreleased_version(db_session, matrix_service, version)
    else:
        dao = build_filesystem_dao(db_session, NEW_DEFAULT_STUDY_VERSION, command_context, study_factory, tmp_path)
        dao.get_file_study().config.version = version
        return dao


@pytest.fixture(params=["db", "fs"], ids=["database", "filesystem"])
def dao_10_3(
    request: pytest.FixtureRequest,
    db_session: Session,
    matrix_service: ISimpleMatrixService,
    command_context: "CommandContext",
    tmp_path: Path,
    study_factory: StudyFactory,
) -> StudyDao:
    """A DAO parameterized over both backends (v10.3)."""
    # TODO: once v10.3 is released (template available), use `build_db_dao` / `build_filesystem_dao` directly.
    return _build_dao_unreleased_version(
        request.param, STUDY_VERSION_10_3, db_session, matrix_service, command_context, tmp_path, study_factory
    )


def build_reserve_definition(reserve_name: str) -> ReserveDefinition:
    return ReserveDefinition(
        name=reserve_name,
        type=ReserveType.UP,
        failure_cost=10.0,
        spillage_cost=5.0,
        reference_activation_duration=3,
        power_activation_ratio=0.4,
        energy_activation_ratio=0.9,
    )


@dataclass
class RealCaseStudy:
    area1: str
    area2: str
    thermal_id: str
    renewable_id: str
    sts_id: str
    sts_constraint_id: str
    bc_both_id: ConstraintId
    bc_eq_id: ConstraintId
    dataframes: list[pl.DataFrame]


def build_real_case_study(dao: StudyDao, null_matrices: bool = False) -> RealCaseStudy:
    """
    If `null_matrices` is True, the created matrices will all be the same empty matrix.
    Otherwise, the matrices will be created with different contents to diversify tests.
    """
    matrix_service = dao.matrix_service
    if null_matrices:
        dataframes = [pl.DataFrame(orient="row")] * 43
    else:
        base_data = [[1, 2.5], [3, 4.7]]
        dataframes = [pl.DataFrame(data=[[a + i, b + i] for a, b in base_data], orient="row") for i in range(43)]

    (
        load_df,
        solar_df,
        wind_df,
        reserves_df,
        misc_gen_df,
        link_series_df,
        link_direct_df,
        link_indirect_df,
        thermal_prepro_df,
        thermal_modulation_df,
        thermal_series_df,
        thermal_fuel_cost_df,
        thermal_co2_cost_df,
        renewable_series_df,
        sts_pmax_injection_df,
        sts_pmax_withdrawal_df,
        sts_lower_rule_curve_df,
        sts_upper_rule_curve_df,
        sts_inflows_df,
        sts_cost_injection_df,
        sts_cost_withdrawal_df,
        sts_cost_level_df,
        sts_cost_variation_injection_df,
        sts_cost_variation_withdrawal_df,
        sts_constraint_matrix_df,
        hydro_maxpower_df,
        hydro_reservoir_df,
        hydro_energy_df,
        hydro_run_of_river_df,
        hydro_modulation_df,
        hydro_credit_modulations_df,
        hydro_inflow_pattern_df,
        hydro_water_values_df,
        hydro_mingen_df,
        hydro_max_hourly_gen_power_df,
        hydro_max_hourly_pump_power_df,
        hydro_max_daily_gen_energy_df,
        hydro_max_daily_pump_energy_df,
        xpansion_capacity_df,
        xpansion_weight_df,
        bc_lt_df,
        bc_gt_df,
        bc_eq_df,
    ) = dataframes

    load_id = matrix_service.create(load_df)
    solar_id = matrix_service.create(solar_df)
    wind_id = matrix_service.create(wind_df)
    reserves_id = matrix_service.create(reserves_df)
    misc_gen_id = matrix_service.create(misc_gen_df)
    link_series_id = matrix_service.create(link_series_df)
    link_direct_id = matrix_service.create(link_direct_df)
    link_indirect_id = matrix_service.create(link_indirect_df)
    thermal_prepro_id = matrix_service.create(thermal_prepro_df)
    thermal_modulation_id = matrix_service.create(thermal_modulation_df)
    thermal_series_id = matrix_service.create(thermal_series_df)
    thermal_fuel_cost_id = matrix_service.create(thermal_fuel_cost_df)
    thermal_co2_cost_id = matrix_service.create(thermal_co2_cost_df)
    renewable_series_id = matrix_service.create(renewable_series_df)
    sts_pmax_injection_id = matrix_service.create(sts_pmax_injection_df)
    sts_pmax_withdrawal_id = matrix_service.create(sts_pmax_withdrawal_df)
    sts_lower_rule_curve_id = matrix_service.create(sts_lower_rule_curve_df)
    sts_upper_rule_curve_id = matrix_service.create(sts_upper_rule_curve_df)
    sts_inflows_id = matrix_service.create(sts_inflows_df)
    sts_cost_injection_id = matrix_service.create(sts_cost_injection_df)
    sts_cost_withdrawal_id = matrix_service.create(sts_cost_withdrawal_df)
    sts_cost_level_id = matrix_service.create(sts_cost_level_df)
    sts_cost_variation_injection_id = matrix_service.create(sts_cost_variation_injection_df)
    sts_cost_variation_withdrawal_id = matrix_service.create(sts_cost_variation_withdrawal_df)
    sts_constraint_matrix_id = matrix_service.create(sts_constraint_matrix_df)
    hydro_maxpower_id = matrix_service.create(hydro_maxpower_df)
    hydro_reservoir_id = matrix_service.create(hydro_reservoir_df)
    hydro_energy_id = matrix_service.create(hydro_energy_df)
    hydro_run_of_river_id = matrix_service.create(hydro_run_of_river_df)
    hydro_modulation_id = matrix_service.create(hydro_modulation_df)
    hydro_credit_modulations_id = matrix_service.create(hydro_credit_modulations_df)
    hydro_inflow_pattern_id = matrix_service.create(hydro_inflow_pattern_df)
    hydro_water_values_id = matrix_service.create(hydro_water_values_df)
    hydro_mingen_id = matrix_service.create(hydro_mingen_df)
    hydro_max_hourly_gen_power_id = matrix_service.create(hydro_max_hourly_gen_power_df)
    hydro_max_hourly_pump_power_id = matrix_service.create(hydro_max_hourly_pump_power_df)
    hydro_max_daily_gen_energy_id = matrix_service.create(hydro_max_daily_gen_energy_df)
    hydro_max_daily_pump_energy_id = matrix_service.create(hydro_max_daily_pump_energy_df)
    xpansion_capacity_id = matrix_service.create(xpansion_capacity_df)
    xpansion_weight_id = matrix_service.create(xpansion_weight_df)

    # Create `load`, `solar`, `wind`, `reserves` and `misc-gen` matrices in DB
    area_id = "paris"
    save_area(dao, area_id)
    dao.save_load({area_id: load_id})
    dao.save_solar({area_id: solar_id})
    dao.save_wind({area_id: wind_id})
    dao.save_reserves({area_id: reserves_id})
    dao.save_misc_gen({area_id: misc_gen_id})

    # Also create a link with `series`, `direct_capacity` and `indirect_capacity` matrices.
    area2 = "london"
    save_area(dao, area2)
    dao.save_links([Link(area1=area_id, area2=area2)])
    dao.save_link_series({(area_id, area2): link_series_id})
    dao.save_link_direct_capacities({(area_id, area2): link_direct_id})
    dao.save_link_indirect_capacities({(area_id, area2): link_indirect_id})

    # Create thermal cluster matrices
    thermal_id = "gas_cluster"
    thermal = ThermalCluster(id=thermal_id, name="Gas Cluster")
    initialize_thermal_cluster(thermal, dao.get_version())
    dao.save_thermals({area_id: [thermal]})
    dao.save_thermal_prepro({area_id: {thermal_id: thermal_prepro_id}})
    dao.save_thermal_modulation({area_id: {thermal_id: thermal_modulation_id}})
    dao.save_thermal_series({area_id: {thermal_id: thermal_series_id}})
    dao.save_thermal_fuel_cost({area_id: {thermal_id: thermal_fuel_cost_id}})
    dao.save_thermal_co2_cost({area_id: {thermal_id: thermal_co2_cost_id}})

    # Create renewable cluster matrices
    renewable_id = "battery"
    dao.save_renewable(area_id, RenewableCluster(id=renewable_id, name="Battery Fr"))
    dao.save_renewable_series({area_id: {renewable_id: renewable_series_id}})

    # Create ST Storage matrices
    st_storage_id = "battery_storage"
    storage = STStorage(id=st_storage_id, name="Battery Storage")
    initialize_st_storage(storage, dao.get_version())
    dao.save_st_storages({area_id: [storage]})
    dao.save_st_storage_pmax_injection({area_id: {st_storage_id: sts_pmax_injection_id}})
    dao.save_st_storage_pmax_withdrawal({area_id: {st_storage_id: sts_pmax_withdrawal_id}})
    dao.save_st_storage_lower_rule_curve({area_id: {st_storage_id: sts_lower_rule_curve_id}})
    dao.save_st_storage_upper_rule_curve({area_id: {st_storage_id: sts_upper_rule_curve_id}})
    dao.save_st_storage_inflows({area_id: {st_storage_id: sts_inflows_id}})
    dao.save_st_storage_cost_injection({area_id: {st_storage_id: sts_cost_injection_id}})
    dao.save_st_storage_cost_withdrawal({area_id: {st_storage_id: sts_cost_withdrawal_id}})
    dao.save_st_storage_cost_level({area_id: {st_storage_id: sts_cost_level_id}})
    dao.save_st_storage_cost_variation_injection({area_id: {st_storage_id: sts_cost_variation_injection_id}})
    dao.save_st_storage_cost_variation_withdrawal({area_id: {st_storage_id: sts_cost_variation_withdrawal_id}})

    # Create ST Storage additional constraint matrix
    constraint_id = "constraint_1"
    dao.save_st_storage_additional_constraints(
        {area_id: {st_storage_id: [STStorageAdditionalConstraint(id=constraint_id, name="Constraint 1")]}},
    )
    dao.save_st_storage_constraint_matrices({area_id: {st_storage_id: {constraint_id: sts_constraint_matrix_id}}})

    # Create hydro matrices
    dao.save_hydro_maxpower({area_id: hydro_maxpower_id})
    dao.save_hydro_reservoir({area_id: hydro_reservoir_id})
    dao.save_hydro_energy({area_id: hydro_energy_id})
    dao.save_hydro_run_of_river({area_id: hydro_run_of_river_id})
    dao.save_hydro_modulation({area_id: hydro_modulation_id})
    dao.save_hydro_credit_modulations({area_id: hydro_credit_modulations_id})
    dao.save_hydro_inflow_pattern({area_id: hydro_inflow_pattern_id})
    dao.save_hydro_water_values({area_id: hydro_water_values_id})
    dao.save_hydro_mingen({area_id: hydro_mingen_id})
    dao.save_hydro_max_hourly_gen_power({area_id: hydro_max_hourly_gen_power_id})
    dao.save_hydro_max_hourly_pump_power({area_id: hydro_max_hourly_pump_power_id})
    dao.save_hydro_max_daily_gen_energy({area_id: hydro_max_daily_gen_energy_id})
    dao.save_hydro_max_daily_pump_energy({area_id: hydro_max_daily_pump_energy_id})

    # Create xpansion capacity and weight matrices
    dao.create_xpansion_configuration()
    dao.save_xpansion_capacity({"link_capa.txt": xpansion_capacity_id})
    dao.save_xpansion_weight({"mc_weights.csv": xpansion_weight_id})

    # Create binding constraint matrices — covers LT, GT, and EQ tables
    bc_lt_matrix_id = matrix_service.create(bc_lt_df)
    bc_gt_matrix_id = matrix_service.create(bc_gt_df)
    bc_eq_matrix_id = matrix_service.create(bc_eq_df)
    bc_both_id = ConstraintId("bc_both")
    bc_equal_id = ConstraintId("bc_equal")
    dao.save_constraints(
        [
            BindingConstraint(id=bc_both_id, name=bc_both_id, operator=BindingConstraintOperator.BOTH),
            BindingConstraint(id=bc_equal_id, name=bc_equal_id, operator=BindingConstraintOperator.EQUAL),
        ]
    )
    dao.save_constraint_less_term_matrix({bc_both_id: bc_lt_matrix_id})
    dao.save_constraint_greater_term_matrix({bc_both_id: bc_gt_matrix_id})
    dao.save_constraint_equal_term_matrix({bc_equal_id: bc_eq_matrix_id})

    return RealCaseStudy(
        area1=area_id,
        area2=area2,
        thermal_id=thermal_id,
        renewable_id=renewable_id,
        sts_id=st_storage_id,
        sts_constraint_id=constraint_id,
        bc_both_id=bc_both_id,
        bc_eq_id=bc_equal_id,
        dataframes=dataframes,
    )


def create_area(area_name: str, dao: StudyDao) -> None:
    constants = dao.generator_matrix_constants
    command_context = CommandContext(
        generator_matrix_constants=constants, matrix_service=dao.matrix_service, blob_service=Mock(spec=IBlobService)
    )

    command = CreateArea(area_name=area_name, command_context=command_context, study_version=dao.get_version())
    output = command.apply(dao)
    assert output.status


def check_8_1_gems_library_integrity(library: GemsLibrary) -> None:
    # Metadata
    assert library is not None
    assert library.id == "andromede-v1-models-weo-hybrid"
    assert (
        library.description
        == "Andromede V1 model library - without expectation operators - allows hybrid connections (i.e. connections between Andromede models and Antares legacy area)"
    )
    assert library.version is None
    assert library.taxonomy == "antares_legacy_taxonomy"
    # Port types
    assert len(library.port_types) == 1
    port_type = library.port_types[0]
    assert port_type.id == "flow"
    assert port_type.description == "A port which transfers power flow"
    assert len(port_type.fields) == 1
    assert port_type.fields[0].id == "flow"
    assert port_type.thermal_capacity_connection is None
    assert port_type.area_connection is not None
    assert port_type.area_connection.spillage_bound is None
    assert port_type.area_connection.injection_to_balance == "flow"
    assert port_type.area_connection.unsupplied_energy_bound is None
    # Models
    assert len(library.models) == 2
    first_model = library.models[0]
    assert first_model.id == "dsr"
    assert first_model.description is None
    assert first_model.taxonomy_category == "consumption"
    assert first_model.properties == []
    assert len(first_model.parameters) == 2
    assert first_model.parameters[0].id == "curtailment_price"
    assert first_model.parameters[0].time_dependent is False
    assert first_model.parameters[0].scenario_dependent is False
    assert first_model.parameters[1].id == "max_load"
    assert first_model.parameters[1].time_dependent is True
    assert first_model.parameters[1].scenario_dependent is True
    assert len(first_model.ports) == 1
    assert first_model.ports[0].id == "balance_port"
    assert first_model.ports[0].type == "flow"
    assert first_model.constraints == []
    assert len(first_model.objective_contributions) == 1
    assert first_model.objective_contributions[0].id == "objective"
    assert first_model.objective_contributions[0].expression == "sum(curtailment * curtailment_price)"
    assert len(first_model.variables) == 1
    assert first_model.variables[0].id == "curtailment"
    assert first_model.variables[0].lower_bound == 0.0
    assert first_model.variables[0].upper_bound == "max_load"
    assert first_model.variables[0].variable_type.value == "continuous"

    second_model = library.models[1]
    assert second_model.id == "electrolyser"
    assert second_model.description is None
    assert second_model.taxonomy_category == "coupling_models"
    assert second_model.properties == []
    assert len(second_model.parameters) == 2
    assert second_model.parameters[0].id == "efficiency"
    assert second_model.parameters[0].time_dependent is False
    assert second_model.parameters[0].scenario_dependent is False
    assert second_model.parameters[1].id == "p_max"
    assert second_model.parameters[1].time_dependent is True
    assert second_model.parameters[1].scenario_dependent is True
    assert len(second_model.ports) == 2
    assert second_model.ports[0].id == "hydrogen_port"
    assert second_model.ports[0].type == "flow"
    assert second_model.ports[1].id == "power_port"
    assert second_model.ports[1].type == "flow"
    assert second_model.constraints == []
    assert second_model.objective_contributions == []
    assert len(second_model.variables) == 1
    assert second_model.variables[0].id == "power"
    assert second_model.variables[0].lower_bound == 0.0
    assert second_model.variables[0].upper_bound == "p_max"
    assert second_model.variables[0].variable_type.value == "continuous"


def check_gems_system_integrity(system: GemsSystem, matrix_service: ISimpleMatrixService) -> None:
    assert system is not None
    assert system.id == "System 8_1"
    assert system.description == "Electrolyser - V8.6"
    assert len(system.components) == 3

    first_component = system.components[0]
    assert first_component.id == "dsr"
    assert first_component.model == "andromede-v1-models-weo-hybrid.dsr"
    assert first_component.parameters is not None
    assert len(first_component.parameters) == 2
    assert first_component.parameters[0].id == "curtailment_price"
    assert first_component.parameters[0].time_dependent is False
    assert first_component.parameters[0].scenario_dependent is False
    assert first_component.parameters[0].value == 10
    assert first_component.parameters[1].id == "max_load"
    assert first_component.parameters[1].time_dependent is True
    assert first_component.parameters[1].scenario_dependent is False
    assert first_component.integer_strategy is not None
    assert first_component.integer_strategy.id.value == "heuristic"
    assert first_component.integer_strategy.heuristic_id is not None
    assert first_component.integer_strategy.heuristic_id.value == "fast"

    first_component_value = matrix_service.get(str(first_component.parameters[1].value))
    assert first_component_value is not None
    expected = pl.DataFrame([10.122, 12.344, 14.0, 16.566, 18.788, 20.5], orient="row", schema=["0"])
    assert first_component_value.equals(expected)

    second_component = system.components[1]
    assert second_component.id == "electrolyser"
    assert second_component.model == "andromede-v1-models-weo-hybrid.electrolyser"
    assert second_component.scenario_group == "sg1"
    assert second_component.parameters is not None
    assert len(second_component.parameters) == 2
    assert second_component.parameters[0].id == "efficiency"
    assert second_component.parameters[0].time_dependent is False
    assert second_component.parameters[0].scenario_dependent is False
    assert second_component.parameters[0].value == 0.7
    assert second_component.parameters[1].id == "p_max"
    assert second_component.parameters[1].time_dependent is True
    assert second_component.parameters[1].scenario_dependent is True
    assert second_component.integer_strategy is not None
    assert second_component.integer_strategy.id.value == "relaxed"
    assert second_component.integer_strategy.heuristic_id is None

    second_component_value = matrix_service.get(str(second_component.parameters[1].value))
    assert second_component_value is not None
    expected_matrix = pl.DataFrame(
        [
            [2.2, 4.4, 6.6, 8.8, 10.10, 12.12, 14.14, 16.16],
            [3.3, 6.6, 9.9, 12.12, 15.15, 18.18, 21.21, 24.24],
            [4.4, 8.8, 12.12, 16.16, 20.20, 24.24, 28.28, 32.32],
        ],
        orient="row",
        schema=["0", "1", "2", "3", "4", "5", "6", "7"],
    )
    assert second_component_value.equals(expected_matrix)

    third_component = system.components[2]
    assert third_component.id == "electrolyser2"
    assert third_component.model == "andromede-v1-models-weo-hybrid.electrolyser"
    assert third_component.scenario_group == "sg1"
    assert third_component.parameters is not None
    assert len(third_component.parameters) == 2
    assert third_component.parameters[0].id == "efficiency"
    assert third_component.parameters[0].time_dependent is False
    assert third_component.parameters[0].scenario_dependent is False
    assert third_component.parameters[0].value == 1.4
    assert third_component.parameters[1].id == "p_max"
    assert third_component.parameters[1].time_dependent is True
    assert third_component.parameters[1].scenario_dependent is True
    assert third_component.integer_strategy is None

    third_component_value = matrix_service.get(str(third_component.parameters[1].value))
    assert third_component_value is not None
    assert third_component_value.equals(expected_matrix)

    assert system.connections is not None
    assert len(system.connections) == 1
    connection = system.connections[0]
    assert connection.component1 == "dsr"
    assert connection.component2 == "electrolyser"
    assert connection.port1 == "balance_port"
    assert connection.port2 == "hydrogen_port"

    # Area ids are lowercased, as Antares Simulator does
    assert system.area_connections == [
        GemsAreaConnection(component="electrolyser", port="hydrogen_port", area="west-h2"),
        GemsAreaConnection(component="electrolyser", port="power_port", area="west"),
    ]
    assert system.thermal_capacity_connections == [
        GemsThermalCapacityConnection.model_validate(
            {
                "component": "electrolyser",
                "port": "power_port",
                "thermalComponent": {"area": "west", "clusterId": "gas_cluster"},
            }
        )
    ]


def add_system_file_to_study_dao(dao: StudyDao) -> GemsSystem:
    # Add the library and the legacy objects first, as the system file requires them
    add_library_file_to_study_dao(dao)
    add_legacy_objects_to_study_dao(dao)
    dao.save_gems_scenario_builder(
        GemsScenarioBuilder(scenario_groups={"sg1": [GemsScBuilderMapping(mc_scenario=0, time_series_index=1)]})
    )

    gems_system_asset_path = ASSETS_PATH / "gems" / "system" / "system.yml"
    content = YAMLReader().read(gems_system_asset_path)["system"]
    system = parse_gems_system(content)

    # The system file references dependent parameters by data series id, matching the real-world
    # file-based `system.yml` convention. `save_components` reads the matrix from an actual file, so
    # we resolve those ids to the matching CSV asset before saving. File studies expect matrix ids instead,
    # so the matrices are created beforehand in the matrix store.
    for component in system.components:
        for parameter in component.parameters:
            if parameter.is_dataseries():
                for extension in {".csv", ".tsv"}:
                    file_path = DATA_SERIES_PATH / f"{parameter.get_value_as_str()}{extension}"
                    if file_path.exists():
                        add_file_content_to_matrix_store(dao, parameter, file_path)

    dao.save_system(system)
    return system


def add_taxonomy_file_to_study_dao(dao: StudyDao) -> None:
    gems_taxonomy_asset_path = ASSETS_PATH / "gems" / "taxonomy" / "taxonomy.yml"
    content = YAMLReader().read(gems_taxonomy_asset_path)["taxonomy"]
    dao.save_taxonomy(parse_gems_taxonomy(content))


def add_library_file_to_study_dao(dao: StudyDao) -> None:
    add_taxonomy_file_to_study_dao(dao)
    gems_library_asset_path = ASSETS_PATH / "gems" / "libraries" / "8_1_simulator_nr_tests.yml"
    content = YAMLReader().read(gems_library_asset_path)["library"]
    library = parse_gems_library(content)
    dao.save_library(library)


def add_legacy_objects_to_study_dao(dao: StudyDao) -> None:
    # Legacy objects referenced by the system file asset
    save_area(dao, "west")
    save_area(dao, "West-H2")
    cluster = ThermalCluster(id="gas_cluster", name="Gas_Cluster")
    initialize_thermal_cluster(cluster, dao.get_version())
    dao.save_thermals({"west": [cluster]})


def add_file_content_to_matrix_store(dao: StudyDao, parameter: GemsParameters, csv_path: Path) -> None:
    parameter.value = dao.matrix_service.create(read_gems_tsv(csv_path))


def check_gems_taxonomy_integrity(taxonomy: GemsTaxonomy) -> None:
    assert taxonomy is not None
    assert taxonomy.id == "antares_legacy_taxonomy"
    assert taxonomy.description == "GEMS taxonomy configuration for Antares Legacy Models."
    assert len(taxonomy.categories) == 15

    categories_by_id = {c.id: c for c in taxonomy.categories}
    assert sorted(categories_by_id) == [
        "balance",
        "capacity_investment_decisions",
        "consumption",
        "coupling_models",
        "dispatchable_generation",
        "fatal_consumption",
        "fatal_generation",
        "generation",
        "link",
        "long_term_storage",
        "long_term_storage_with_watervalues",
        "miscellaneous_fatal_generation",
        "renewable_fatal_generation",
        "short_term_storage",
        "storage",
    ]

    balance = categories_by_id["balance"]
    assert balance.id == "balance"
    assert balance.parent_category is None
    assert balance.variables == [{"id": "unsupplied_energy"}, {"id": "spilled_energy"}]
    assert balance.ports == [{"id": "balance_port"}]
    assert balance.binding_constraints == [{"id": "balance"}]
    assert balance.extra_outputs is not None
    assert len(balance.extra_outputs) == 5

    generation = categories_by_id["generation"]
    assert generation.id == "generation"
    assert generation.parent_category is None
    assert generation.ports == [{"id": "balance_port"}]

    dispatchable = categories_by_id["dispatchable_generation"]
    assert dispatchable.id == "dispatchable_generation"
    assert dispatchable.parent_category == "generation"
    assert dispatchable.variables == [{"id": "generation_power"}]
    assert dispatchable.properties == [{"id": "technology"}]


def prepare_catalog_taxonomy(dao: StudyDao, taxonomy_id: str = "antares_legacy_taxonomy") -> None:
    dao.save_taxonomy(GemsTaxonomy.model_validate({"id": taxonomy_id, "categories": [{"id": "balance"}]}))


def assert_catalogs_equal(actual: list[GemsCatalog], expected: list[GemsCatalog]) -> None:
    def normalize(catalog: GemsCatalog) -> GemsCatalog:
        return catalog.model_copy(update={"metrics_definition": sorted(catalog.metrics_definition, key=lambda m: m.id)})

    assert [normalize(catalog) for catalog in actual] == [normalize(catalog) for catalog in expected]

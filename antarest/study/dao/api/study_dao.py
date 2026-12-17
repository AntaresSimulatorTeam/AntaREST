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
from abc import abstractmethod
from collections.abc import Sequence
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import polars as pl
from antares.study.version import StudyVersion
from typing_extensions import override

from antarest.core.model import GemsId
from antarest.study.business.model.area_model import AreaInfo, AreaUI, AreaUIData
from antarest.study.business.model.area_properties_model import AreaProperties
from antarest.study.business.model.binding_constraint_model import BindingConstraint, ConstraintId
from antarest.study.business.model.config.adequacy_patch_model import AdequacyPatchParameters
from antarest.study.business.model.config.advanced_parameters_model import AdvancedParameters
from antarest.study.business.model.config.compatibility_parameters_model import CompatibilityParameters
from antarest.study.business.model.config.general_model import GeneralConfig
from antarest.study.business.model.config.optimization_config_model import OptimizationPreferences
from antarest.study.business.model.config.playlist_model import Playlist
from antarest.study.business.model.config.timeseries_config_model import TimeSeriesConfiguration
from antarest.study.business.model.district_model import District
from antarest.study.business.model.gems.calendar import GemsCalendar
from antarest.study.business.model.gems.catalog import GemsCatalog
from antarest.study.business.model.gems.library import GemsLibrary
from antarest.study.business.model.gems.optim_config import GemsOptimConfig
from antarest.study.business.model.gems.scenario_builder import (
    GemsScBuilderMappings,
    GemsScenarioBuilder,
)
from antarest.study.business.model.gems.system import GemsComponent, GemsSystem
from antarest.study.business.model.gems.taxonomy import GemsTaxonomy
from antarest.study.business.model.hydro_allocation_model import HydroAllocation
from antarest.study.business.model.hydro_correlation_model import HydroCorrelation, HydroCorrelationMatrix
from antarest.study.business.model.hydro_model import HydroManagement, HydroProperties, InflowStructure
from antarest.study.business.model.layer_model import Layer
from antarest.study.business.model.link_model import Link
from antarest.study.business.model.renewable_cluster_model import RenewableCluster
from antarest.study.business.model.reserve_certification_model import (
    HydroReserveCertificationMapping,
    StorageReserveCertificationMapping,
    ThermalReserveCertificationMapping,
)
from antarest.study.business.model.reserve_definition_model import ReserveDefinition
from antarest.study.business.model.reserve_symmetries_model import ReserveSymmetries
from antarest.study.business.model.reserves_global_parameters_model import ReservesGlobalParameters
from antarest.study.business.model.scenario_builder_model import AnyScenarios, Ruleset, ScenarioType
from antarest.study.business.model.sts_model import (
    STStorage,
    STStorageAdditionalConstraint,
    STStorageAdditionalConstraintsMap,
)
from antarest.study.business.model.thematic_trimming_model import ThematicTrimming
from antarest.study.business.model.thermal_cluster_model import ThermalCluster
from antarest.study.business.model.user_model import UserResourceDataCreation
from antarest.study.business.model.xpansion_model import (
    XpansionAdequacyCriterion,
    XpansionCandidate,
    XpansionResourceFileType,
    XpansionSettings,
    XpansionSettingsUpdate,
)
from antarest.study.dao.api.adequacy_patch_parameters_dao import (
    AdequacyPatchParametersDao,
    ReadOnlyAdequacyPatchParametersDao,
)
from antarest.study.dao.api.advanced_parameters_dao import AdvancedParametersDao, ReadOnlyAdvancedParametersDao
from antarest.study.dao.api.area_dao import AreaDao, ReadOnlyAreaDao
from antarest.study.dao.api.area_properties_dao import AreaPropertiesDao, ReadOnlyAreaPropertiesDao
from antarest.study.dao.api.binding_constraint_dao import ConstraintDao, ReadOnlyConstraintDao
from antarest.study.dao.api.compatibility_parameters_dao import (
    CompatibilityParametersDao,
    ReadOnlyCompatibilityParametersDao,
)
from antarest.study.dao.api.district_dao import DistrictDao, ReadOnlyDistrictDao
from antarest.study.dao.api.gems_calendar_dao import GemsCalendarDao, ReadOnlyGemsCalendarDao
from antarest.study.dao.api.gems_catalog_dao import GemsCatalogDao, ReadOnlyGemsCatalogDao
from antarest.study.dao.api.gems_library_dao import GemsLibraryDao, ReadOnlyGemsLibraryDao
from antarest.study.dao.api.gems_optim_config_dao import GemsOptimConfigDao, ReadOnlyGemsOptimConfigDao
from antarest.study.dao.api.gems_scenario_builder_dao import GemsScenarioBuilderDao, ReadOnlyGemsScenarioBuilderDao
from antarest.study.dao.api.gems_system_dao import GemsSystemDao, ReadOnlyGemsSystemDao
from antarest.study.dao.api.gems_taxonomy_dao import GemsTaxonomyDao, ReadOnlyGemsTaxonomyDao
from antarest.study.dao.api.general_config_dao import GeneralConfigDao, ReadOnlyGeneralConfigDao
from antarest.study.dao.api.hydro_dao import HydroDao, ReadOnlyHydroDao
from antarest.study.dao.api.layer_dao import LayerDao, ReadOnlyLayerDao
from antarest.study.dao.api.link_dao import LinkDao, ReadOnlyLinkDao
from antarest.study.dao.api.optimization_preferences_dao import (
    OptimizationPreferencesDao,
    ReadOnlyOptimizationPreferencesDao,
)
from antarest.study.dao.api.playlist_config_dao import PlaylistConfigDao, ReadOnlyPlaylistConfigDao
from antarest.study.dao.api.renewable_dao import ReadOnlyRenewableDao, RenewableDao
from antarest.study.dao.api.reserve_certification_dao import (
    ReadOnlyReserveCertificationDao,
    ReserveCertificationDao,
)
from antarest.study.dao.api.reserve_definition_dao import (
    ReadOnlyReserveDefinitionDao,
    ReserveDefinitionDao,
)
from antarest.study.dao.api.reserve_symmetries_dao import (
    ReadOnlyReserveSymmetriesDao,
    ReserveSymmetriesDao,
)
from antarest.study.dao.api.reserves_global_parameters_dao import (
    ReadOnlyReservesGlobalParametersDao,
    ReservesGlobalParametersDao,
)
from antarest.study.dao.api.scenario_builder_dao import ReadOnlyScenarioBuilderDao, ScenarioBuilderDao
from antarest.study.dao.api.st_storage_dao import ReadOnlySTStorageDao, STStorageDao
from antarest.study.dao.api.thematic_trimming_dao import ReadOnlyThematicTrimmingDao, ThematicTrimmingDao
from antarest.study.dao.api.thermal_dao import ReadOnlyThermalDao, ThermalDao
from antarest.study.dao.api.timeseries_config_dao import ReadOnlyTimeSeriesConfigDao, TimeSeriesConfigDao
from antarest.study.dao.api.user_resources_dao import ReadOnlyUserResourcesDao, UserResourcesDao
from antarest.study.dao.api.xpansion_dao import ReadOnlyXpansionDao, XpansionDao
from antarest.study.dao.common import (
    AreaId,
    AreaSeriesMapping,
    BindingConstraintSeriesMapping,
    HydroReserveSymmetriesMapping,
    LinkSeriesMapping,
    RenewableSeriesMapping,
    ReserveDefinitionsMapping,
    ReserveNeedsMapping,
    StStorageConstraintSeriesMapping,
    StStorageId,
    STStorageReserveSymmetriesMapping,
    StStorageSeriesMapping,
    ThermalId,
    ThermalReserveSymmetriesMapping,
    ThermalSeriesMapping,
    XpansionCapacitiesMapping,
    XpansionConstraintsMapping,
    XpansionWeightsMapping,
)
from antarest.study.dtos import StudyDataSynthesis
from antarest.study.model import StudyMetadataUpdate
from antarest.study.storage.rawstudy.model.filesystem.factory import FileStudy

if TYPE_CHECKING:
    from antarest.matrixstore.service import ISimpleMatrixService
    from antarest.study.storage.variantstudy.business.matrix_constants_generator import GeneratorMatrixConstants


class ReadOnlyStudyDao(
    ReadOnlyLinkDao,
    ReadOnlyThermalDao,
    ReadOnlyRenewableDao,
    ReadOnlyConstraintDao,
    ReadOnlySTStorageDao,
    ReadOnlyHydroDao,
    ReadOnlyGeneralConfigDao,
    ReadOnlyOptimizationPreferencesDao,
    ReadOnlyAdvancedParametersDao,
    ReadOnlyCompatibilityParametersDao,
    ReadOnlyXpansionDao,
    ReadOnlyThematicTrimmingDao,
    ReadOnlyAdequacyPatchParametersDao,
    ReadOnlyTimeSeriesConfigDao,
    ReadOnlyDistrictDao,
    ReadOnlyLayerDao,
    ReadOnlyPlaylistConfigDao,
    ReadOnlyUserResourcesDao,
    ReadOnlyAreaPropertiesDao,
    ReadOnlyScenarioBuilderDao,
    ReadOnlyAreaDao,
    ReadOnlyReservesGlobalParametersDao,
    ReadOnlyReserveDefinitionDao,
    ReadOnlyReserveCertificationDao,
    ReadOnlyReserveSymmetriesDao,
    ReadOnlyGemsLibraryDao,
    ReadOnlyGemsSystemDao,
    ReadOnlyGemsCatalogDao,
    ReadOnlyGemsTaxonomyDao,
    ReadOnlyGemsScenarioBuilderDao,
    ReadOnlyGemsCalendarDao,
    ReadOnlyGemsOptimConfigDao,
):
    @abstractmethod
    def get_study_id(self) -> str:
        raise NotImplementedError()

    @abstractmethod
    def get_version(self) -> StudyVersion:
        raise NotImplementedError()

    @abstractmethod
    def get_comments(self) -> str:
        raise NotImplementedError()

    @abstractmethod
    def get_synthesis(self) -> StudyDataSynthesis:
        raise NotImplementedError()

    @property
    def matrix_service(self) -> "ISimpleMatrixService":
        raise NotImplementedError()

    @property
    def generator_matrix_constants(self) -> "GeneratorMatrixConstants":
        raise NotImplementedError()


class StudyDao(
    ReadOnlyStudyDao,
    LinkDao,
    ThermalDao,
    RenewableDao,
    ConstraintDao,
    STStorageDao,
    HydroDao,
    GeneralConfigDao,
    OptimizationPreferencesDao,
    AdvancedParametersDao,
    CompatibilityParametersDao,
    XpansionDao,
    ThematicTrimmingDao,
    AdequacyPatchParametersDao,
    TimeSeriesConfigDao,
    DistrictDao,
    LayerDao,
    PlaylistConfigDao,
    UserResourcesDao,
    ScenarioBuilderDao,
    AreaPropertiesDao,
    AreaDao,
    ReservesGlobalParametersDao,
    ReserveDefinitionDao,
    ReserveCertificationDao,
    ReserveSymmetriesDao,
    GemsLibraryDao,
    GemsSystemDao,
    GemsCatalogDao,
    GemsTaxonomyDao,
    GemsScenarioBuilderDao,
    GemsCalendarDao,
    GemsOptimConfigDao,
):
    """
    Abstraction for access to study data. Handles all reading
    and writing from underlying storage format.
    """

    def read_only(self) -> ReadOnlyStudyDao:
        """
        Returns a read only version of this DAO,
        to ensure it's not used for writing.
        """
        return ReadOnlyAdapter(self)

    @abstractmethod
    def get_file_study(self) -> FileStudy:
        """
        To ease transition, to be removed when all goes through other methods
        """
        raise NotImplementedError()

    @abstractmethod
    def save_comments(self, comments: str) -> None:
        raise NotImplementedError()

    @abstractmethod
    def update_antares_file(self, metadata: StudyMetadataUpdate) -> None:
        """
        Update the study.antares file

        For file-based storage, this updates the actual file.
        For database storage, this is a no-op (metadata is stored in DB).

        Args:
            metadata: The StudyMetadata object to use
        """
        raise NotImplementedError()

    @abstractmethod
    def update_cache(self) -> None:
        raise NotImplementedError()


class ReadOnlyAdapter(ReadOnlyStudyDao):
    """
    Adapts a full DAO as a read only DAO without modification methods.
    """

    def __init__(self, adaptee: StudyDao):
        self._adaptee = adaptee

    @override
    def get_study_id(self) -> str:
        return self._adaptee.get_study_id()

    @override
    def get_version(self) -> StudyVersion:
        return self._adaptee.get_version()

    @override
    def get_comments(self) -> str:
        return self._adaptee.get_comments()

    @override
    def get_synthesis(self) -> StudyDataSynthesis:
        return self._adaptee.get_synthesis()

    @override
    @property
    def matrix_service(self) -> "ISimpleMatrixService":
        return self._adaptee.matrix_service

    @override
    @property
    def generator_matrix_constants(self) -> "GeneratorMatrixConstants":
        return self._adaptee.generator_matrix_constants

    @override
    def get_links(self) -> Sequence[Link]:
        return self._adaptee.get_links()

    @override
    def get_link(self, area1_id: str, area2_id: str) -> Link:
        return self._adaptee.get_link(area1_id, area2_id)

    @override
    def link_exists(self, area1_id: str, area2_id: str) -> bool:
        return self._adaptee.link_exists(area1_id, area2_id)

    @override
    def get_link_indirect_capacities(self, area_from: str, area_to: str) -> pl.DataFrame:
        return self._adaptee.get_link_indirect_capacities(area_from, area_to)

    @override
    def get_link_direct_capacities(self, area_from: str, area_to: str) -> pl.DataFrame:
        return self._adaptee.get_link_direct_capacities(area_from, area_to)

    @override
    def get_link_series(self, area_from: str, area_to: str) -> pl.DataFrame:
        return self._adaptee.get_link_series(area_from, area_to)

    @override
    def get_all_links_series(self) -> LinkSeriesMapping:
        return self._adaptee.get_all_links_series()

    @override
    def get_all_links_indirect_capacities(self) -> LinkSeriesMapping:
        return self._adaptee.get_all_links_indirect_capacities()

    @override
    def get_all_links_direct_capacities(self) -> LinkSeriesMapping:
        return self._adaptee.get_all_links_direct_capacities()

    @override
    def get_all_thermals(self) -> dict[str, dict[str, ThermalCluster]]:
        return self._adaptee.get_all_thermals()

    @override
    def get_all_thermals_for_area(self, area_id: str) -> Sequence[ThermalCluster]:
        return self._adaptee.get_all_thermals_for_area(area_id)

    @override
    def get_thermal(self, area_id: str, thermal_id: str) -> ThermalCluster:
        return self._adaptee.get_thermal(area_id, thermal_id)

    @override
    def thermal_exists(self, area_id: str, thermal_id: str) -> bool:
        return self._adaptee.thermal_exists(area_id, thermal_id)

    @override
    def get_thermal_prepro(self, area_id: str, thermal_id: str) -> pl.DataFrame:
        return self._adaptee.get_thermal_prepro(area_id, thermal_id)

    @override
    def get_thermal_modulation(self, area_id: str, thermal_id: str) -> pl.DataFrame:
        return self._adaptee.get_thermal_modulation(area_id, thermal_id)

    @override
    def get_thermal_series(self, area_id: str, thermal_id: str) -> pl.DataFrame:
        return self._adaptee.get_thermal_series(area_id, thermal_id)

    @override
    def get_thermal_fuel_cost(self, area_id: str, thermal_id: str) -> pl.DataFrame:
        return self._adaptee.get_thermal_fuel_cost(area_id, thermal_id)

    @override
    def get_thermal_co2_cost(self, area_id: str, thermal_id: str) -> pl.DataFrame:
        return self._adaptee.get_thermal_co2_cost(area_id, thermal_id)

    @override
    def get_all_thermals_co2_cost(self) -> ThermalSeriesMapping:
        return self._adaptee.get_all_thermals_co2_cost()

    @override
    def get_all_thermals_fuel_cost(self) -> ThermalSeriesMapping:
        return self._adaptee.get_all_thermals_fuel_cost()

    @override
    def get_all_thermals_series(self) -> ThermalSeriesMapping:
        return self._adaptee.get_all_thermals_series()

    @override
    def get_all_thermals_modulation(self) -> ThermalSeriesMapping:
        return self._adaptee.get_all_thermals_modulation()

    @override
    def get_all_thermals_prepro(self) -> ThermalSeriesMapping:
        return self._adaptee.get_all_thermals_prepro()

    @override
    def get_all_renewables(self) -> dict[str, dict[str, RenewableCluster]]:
        return self._adaptee.get_all_renewables()

    @override
    def get_all_renewables_for_area(self, area_id: str) -> Sequence[RenewableCluster]:
        return self._adaptee.get_all_renewables_for_area(area_id)

    @override
    def get_renewable(self, area_id: str, renewable_id: str) -> RenewableCluster:
        return self._adaptee.get_renewable(area_id, renewable_id)

    @override
    def renewable_exists(self, area_id: str, renewable_id: str) -> bool:
        return self._adaptee.renewable_exists(area_id, renewable_id)

    @override
    def get_renewable_series(self, area_id: str, renewable_id: str) -> pl.DataFrame:
        return self._adaptee.get_renewable_series(area_id, renewable_id)

    @override
    def get_all_renewables_series(self) -> RenewableSeriesMapping:
        return self._adaptee.get_all_renewables_series()

    @override
    def get_all_constraints(self) -> dict[ConstraintId, BindingConstraint]:
        return self._adaptee.get_all_constraints()

    @override
    def get_constraint(self, constraint_id: ConstraintId) -> BindingConstraint:
        return self._adaptee.get_constraint(constraint_id)

    @override
    def get_constraint_values_matrix(self, constraint_id: ConstraintId) -> pl.DataFrame:
        return self._adaptee.get_constraint_values_matrix(constraint_id)

    @override
    def get_constraint_less_term_matrix(self, constraint_id: ConstraintId) -> pl.DataFrame:
        return self._adaptee.get_constraint_less_term_matrix(constraint_id)

    @override
    def get_constraint_greater_term_matrix(self, constraint_id: ConstraintId) -> pl.DataFrame:
        return self._adaptee.get_constraint_greater_term_matrix(constraint_id)

    @override
    def get_constraint_equal_term_matrix(self, constraint_id: ConstraintId) -> pl.DataFrame:
        return self._adaptee.get_constraint_equal_term_matrix(constraint_id)

    @override
    def get_all_constraint_values_matrix(self) -> BindingConstraintSeriesMapping:
        return self._adaptee.get_all_constraint_values_matrix()

    @override
    def get_all_constraint_less_term_matrix(self) -> BindingConstraintSeriesMapping:
        return self._adaptee.get_all_constraint_less_term_matrix()

    @override
    def get_all_constraint_greater_term_matrix(self) -> BindingConstraintSeriesMapping:
        return self._adaptee.get_all_constraint_greater_term_matrix()

    @override
    def get_all_constraint_equal_term_matrix(self) -> BindingConstraintSeriesMapping:
        return self._adaptee.get_all_constraint_equal_term_matrix()

    @override
    def get_all_st_storages(self) -> dict[str, dict[str, STStorage]]:
        return self._adaptee.get_all_st_storages()

    @override
    def get_all_st_storages_for_area(self, area_id: str) -> Sequence[STStorage]:
        return self._adaptee.get_all_st_storages_for_area(area_id)

    @override
    def get_all_st_storage_reserve_symmetries(self) -> STStorageReserveSymmetriesMapping:
        return self._adaptee.get_all_st_storage_reserve_symmetries()

    @override
    def get_st_storage_reserve_symmetries(self, area_id: AreaId) -> dict[StStorageId, ReserveSymmetries]:
        return self._adaptee.get_st_storage_reserve_symmetries(area_id)

    @override
    def get_st_storage(self, area_id: str, storage_id: str) -> STStorage:
        return self._adaptee.get_st_storage(area_id, storage_id)

    @override
    def st_storage_exists(self, area_id: str, storage_id: str) -> bool:
        return self._adaptee.st_storage_exists(area_id, storage_id)

    @override
    def get_st_storage_pmax_injection(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_pmax_injection(area_id, storage_id)

    @override
    def get_st_storage_pmax_withdrawal(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_pmax_withdrawal(area_id, storage_id)

    @override
    def get_st_storage_lower_rule_curve(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_lower_rule_curve(area_id, storage_id)

    @override
    def get_st_storage_upper_rule_curve(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_upper_rule_curve(area_id, storage_id)

    @override
    def get_st_storage_inflows(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_inflows(area_id, storage_id)

    @override
    def get_st_storage_cost_injection(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_cost_injection(area_id, storage_id)

    @override
    def get_st_storage_cost_withdrawal(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_cost_withdrawal(area_id, storage_id)

    @override
    def get_st_storage_cost_level(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_cost_level(area_id, storage_id)

    @override
    def get_st_storage_cost_variation_injection(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_cost_variation_injection(area_id, storage_id)

    @override
    def get_st_storage_cost_variation_withdrawal(self, area_id: str, storage_id: str) -> pl.DataFrame:
        return self._adaptee.get_st_storage_cost_variation_withdrawal(area_id, storage_id)

    @override
    def get_all_st_storage_pmax_injection(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_pmax_injection()

    @override
    def get_all_st_storage_pmax_withdrawal(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_pmax_withdrawal()

    @override
    def get_all_st_storage_lower_rule_curve(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_lower_rule_curve()

    @override
    def get_all_st_storage_upper_rule_curve(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_upper_rule_curve()

    @override
    def get_all_st_storage_inflows(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_inflows()

    @override
    def get_all_st_storage_cost_injection(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_cost_injection()

    @override
    def get_all_st_storage_cost_withdrawal(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_cost_withdrawal()

    @override
    def get_all_st_storage_cost_level(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_cost_level()

    @override
    def get_all_st_storage_cost_variation_injection(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_cost_variation_injection()

    @override
    def get_all_st_storage_cost_variation_withdrawal(self) -> StStorageSeriesMapping:
        return self._adaptee.get_all_st_storage_cost_variation_withdrawal()

    @override
    def get_st_storage_additional_constraint_matrix(
        self, area_id: str, storage_id: str, constraint_id: str
    ) -> pl.DataFrame:
        return self._adaptee.get_st_storage_additional_constraint_matrix(area_id, storage_id, constraint_id)

    @override
    def get_all_st_storage_additional_constraint_matrices(self) -> StStorageConstraintSeriesMapping:
        return self._adaptee.get_all_st_storage_additional_constraint_matrices()

    @override
    def get_all_hydro_properties(self) -> dict[str, HydroProperties]:
        return self._adaptee.get_all_hydro_properties()

    @override
    def get_hydro_management(self, area_id: str) -> HydroManagement:
        return self._adaptee.get_hydro_management(area_id)

    @override
    def get_inflow_structure(self, area_id: str) -> InflowStructure:
        return self._adaptee.get_inflow_structure(area_id)

    @override
    def get_hydro_allocation(self, area_id: str) -> HydroAllocation:
        return self._adaptee.get_hydro_allocation(area_id)

    @override
    def get_hydro_allocation_matrix(self) -> dict[str, HydroAllocation]:
        return self._adaptee.get_hydro_allocation_matrix()

    @override
    def get_hydro_correlation(self, area_id: str) -> HydroCorrelation:
        return self._adaptee.get_hydro_correlation(area_id)

    @override
    def get_hydro_correlation_matrix(self) -> HydroCorrelationMatrix:
        return self._adaptee.get_hydro_correlation_matrix()

    @override
    def get_hydro_maxpower(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_maxpower(area_id)

    @override
    def get_hydro_reservoir(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_reservoir(area_id)

    @override
    def get_hydro_energy(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_energy(area_id)

    @override
    def get_hydro_run_of_river(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_run_of_river(area_id)

    @override
    def get_hydro_modulation(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_modulation(area_id)

    @override
    def get_hydro_credit_modulations(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_credit_modulations(area_id)

    @override
    def get_hydro_inflow_pattern(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_inflow_pattern(area_id)

    @override
    def get_hydro_water_values(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_water_values(area_id)

    @override
    def get_hydro_mingen(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_mingen(area_id)

    @override
    def get_general_config(self) -> GeneralConfig:
        return self._adaptee.get_general_config()

    @override
    def get_optimization_preferences(self) -> OptimizationPreferences:
        return self._adaptee.get_optimization_preferences()

    @override
    def get_advanced_parameters(self) -> AdvancedParameters:
        return self._adaptee.get_advanced_parameters()

    @override
    def get_compatibility_parameters(self) -> CompatibilityParameters:
        return self._adaptee.get_compatibility_parameters()

    @override
    def get_all_st_storage_additional_constraints(self) -> STStorageAdditionalConstraintsMap:
        return self._adaptee.get_all_st_storage_additional_constraints()

    @override
    def get_st_storage_additional_constraints(
        self, area_id: str, storage_id: str
    ) -> list[STStorageAdditionalConstraint]:
        return self._adaptee.get_st_storage_additional_constraints(area_id, storage_id)

    @override
    def get_all_xpansion_candidates(self) -> list[XpansionCandidate]:
        return self._adaptee.get_all_xpansion_candidates()

    @override
    def get_xpansion_candidate(self, candidate_id: str) -> XpansionCandidate:
        return self._adaptee.get_xpansion_candidate(candidate_id)

    @override
    def checks_xpansion_candidate_coherence(self, candidate: XpansionCandidate) -> None:
        return self._adaptee.checks_xpansion_candidate_coherence(candidate)

    @override
    def checks_xpansion_candidate_can_be_deleted(self, candidate_name: str) -> None:
        return self._adaptee.checks_xpansion_candidate_can_be_deleted(candidate_name)

    @override
    def get_xpansion_settings(self) -> XpansionSettings:
        return self._adaptee.get_xpansion_settings()

    @override
    def checks_xpansion_settings_are_correct(self, settings: XpansionSettingsUpdate) -> None:
        return self._adaptee.checks_xpansion_settings_are_correct(settings)

    @override
    def get_xpansion_resource(self, resource_type: XpansionResourceFileType, filename: str) -> bytes | pl.DataFrame:
        return self._adaptee.get_xpansion_resource(resource_type, filename)

    @override
    def get_xpansion_resources(self, resource_type: XpansionResourceFileType) -> list[str]:
        return self._adaptee.get_xpansion_resources(resource_type)

    @override
    def checks_xpansion_resource_can_be_deleted(self, resource_type: XpansionResourceFileType, filename: str) -> None:
        return self._adaptee.checks_xpansion_resource_can_be_deleted(resource_type, filename)

    @override
    def get_xpansion_adequacy_criterion(self) -> XpansionAdequacyCriterion:
        return self._adaptee.get_xpansion_adequacy_criterion()

    @override
    def get_all_xpansion_weights(self) -> XpansionWeightsMapping:
        return self._adaptee.get_all_xpansion_weights()

    @override
    def get_all_xpansion_capacities(self) -> XpansionCapacitiesMapping:
        return self._adaptee.get_all_xpansion_capacities()

    @override
    def get_all_xpansion_constraints(self) -> XpansionConstraintsMapping:
        return self._adaptee.get_all_xpansion_constraints()

    @override
    def get_thematic_trimming(self) -> ThematicTrimming:
        return self._adaptee.get_thematic_trimming()

    @override
    def get_adequacy_patch_parameters(self) -> AdequacyPatchParameters:
        return self._adaptee.get_adequacy_patch_parameters()

    @override
    def get_timeseries_config(self) -> TimeSeriesConfiguration:
        return self._adaptee.get_timeseries_config()

    @override
    def get_district(self, district_id: str) -> District:
        return self._adaptee.get_district(district_id)

    @override
    def get_districts(self) -> Sequence[District]:
        return self._adaptee.get_districts()

    @override
    def district_exists(self, district_id: str) -> bool:
        return self._adaptee.district_exists(district_id)

    @override
    def get_all_area_ids(self) -> list[str]:
        return self._adaptee.get_all_area_ids()

    @override
    def get_invalid_area_ids(self, areas: list[str]) -> list[str]:
        return self._adaptee.get_invalid_area_ids(areas)

    @override
    def get_layers(self) -> Sequence[Layer]:
        return self._adaptee.get_layers()

    @override
    def layer_exists(self, layer_id: str) -> bool:
        return self._adaptee.layer_exists(layer_id)

    @override
    def get_playlist_config(self) -> Playlist:
        return self._adaptee.get_playlist_config()

    @override
    def get_area_properties(self, area_id: str) -> AreaProperties:
        return self._adaptee.get_area_properties(area_id)

    @override
    def get_all_area_properties(self) -> dict[str, AreaProperties]:
        return self._adaptee.get_all_area_properties()

    @override
    def get_ruleset(self) -> Ruleset:
        return self._adaptee.get_ruleset()

    @override
    def get_scenario_by_type(self, scenario_type: ScenarioType) -> AnyScenarios:
        return self._adaptee.get_scenario_by_type(scenario_type)

    @override
    def get_all_areas_info(self) -> list[AreaInfo]:
        return self._adaptee.get_all_areas_info()

    @override
    def get_all_areas_ui_info(self) -> dict[str, AreaUIData]:
        return self._adaptee.get_all_areas_ui_info()

    @override
    def get_area_ui(self, area_id: str, layer: str = "0") -> AreaUI:
        return self._adaptee.get_area_ui(area_id, layer)

    @override
    def get_all_user_resources(self) -> list[UserResourceDataCreation]:
        return self._adaptee.get_all_user_resources()

    @override
    def get_user_resource(self, resource_path: PurePosixPath) -> bytes:
        return self._adaptee.get_user_resource(resource_path)

    @override
    def get_load(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_load(area_id)

    @override
    def get_misc_gen(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_misc_gen(area_id)

    @override
    def get_reserves(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_reserves(area_id)

    @override
    def get_solar(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_solar(area_id)

    @override
    def get_wind(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_wind(area_id)

    @override
    def get_all_load(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_load()

    @override
    def get_all_misc_gen(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_misc_gen()

    @override
    def get_all_reserves(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_reserves()

    @override
    def get_all_solar(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_solar()

    @override
    def get_all_wind(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_wind()

    @override
    def get_hydro_max_hourly_gen_power(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_max_hourly_gen_power(area_id)

    @override
    def get_hydro_max_hourly_pump_power(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_max_hourly_pump_power(area_id)

    @override
    def get_hydro_max_daily_gen_energy(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_max_daily_gen_energy(area_id)

    @override
    def get_hydro_max_daily_pump_energy(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_max_daily_pump_energy(area_id)

    @override
    def get_hydro_max_daily_reservoir_levels(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_max_daily_reservoir_levels(area_id)

    @override
    def get_hydro_min_daily_reservoir_levels(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_min_daily_reservoir_levels(area_id)

    @override
    def get_hydro_avg_daily_reservoir_levels(self, area_id: str) -> pl.DataFrame:
        return self._adaptee.get_hydro_avg_daily_reservoir_levels(area_id)

    @override
    def get_all_hydro_maxpower(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_maxpower()

    @override
    def get_all_hydro_reservoir(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_reservoir()

    @override
    def get_all_hydro_energy(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_energy()

    @override
    def get_all_hydro_run_of_river(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_run_of_river()

    @override
    def get_all_hydro_modulation(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_modulation()

    @override
    def get_all_hydro_credit_modulations(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_credit_modulations()

    @override
    def get_all_hydro_inflow_pattern(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_inflow_pattern()

    @override
    def get_all_hydro_water_values(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_water_values()

    @override
    def get_all_hydro_mingen(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_mingen()

    @override
    def get_all_hydro_max_hourly_gen_power(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_max_hourly_gen_power()

    @override
    def get_all_hydro_max_hourly_pump_power(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_max_hourly_pump_power()

    @override
    def get_all_hydro_max_daily_gen_energy(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_max_daily_gen_energy()

    @override
    def get_all_hydro_max_daily_pump_energy(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_max_daily_pump_energy()

    @override
    def get_all_hydro_max_daily_reservoir_levels(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_max_daily_reservoir_levels()

    @override
    def get_all_hydro_min_daily_reservoir_levels(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_min_daily_reservoir_levels()

    @override
    def get_all_hydro_avg_daily_reservoir_levels(self) -> AreaSeriesMapping:
        return self._adaptee.get_all_hydro_avg_daily_reservoir_levels()

    @override
    def get_reserves_global_parameters(self, area_id: str) -> ReservesGlobalParameters:
        return self._adaptee.get_reserves_global_parameters(area_id)

    @override
    def get_all_reserves_global_parameters(self) -> dict[str, ReservesGlobalParameters]:
        return self._adaptee.get_all_reserves_global_parameters()

    @override
    def get_all_reserve_definitions(self) -> ReserveDefinitionsMapping:
        return self._adaptee.get_all_reserve_definitions()

    @override
    def get_all_reserve_definitions_for_area(self, area_id: str) -> Sequence[ReserveDefinition]:
        return self._adaptee.get_all_reserve_definitions_for_area(area_id)

    @override
    def get_reserve_definition(self, area_id: str, reserve_id: str) -> ReserveDefinition:
        return self._adaptee.get_reserve_definition(area_id, reserve_id)

    @override
    def reserve_definition_exists(self, area_id: str, reserve_id: str) -> bool:
        return self._adaptee.reserve_definition_exists(area_id, reserve_id)

    @override
    def get_reserve_need(self, area_id: str, reserve_id: str) -> pl.DataFrame:
        return self._adaptee.get_reserve_need(area_id, reserve_id)

    @override
    def get_all_reserve_needs(self) -> ReserveNeedsMapping:
        return self._adaptee.get_all_reserve_needs()

    @override
    def get_all_thermal_reserve_certifications(self) -> dict[AreaId, ThermalReserveCertificationMapping]:
        return self._adaptee.get_all_thermal_reserve_certifications()

    @override
    def get_thermal_reserve_certifications(self, area_id: AreaId) -> ThermalReserveCertificationMapping:
        return self._adaptee.get_thermal_reserve_certifications(area_id)

    @override
    def get_all_thermal_reserve_symmetries(self) -> ThermalReserveSymmetriesMapping:
        return self._adaptee.get_all_thermal_reserve_symmetries()

    @override
    def get_thermal_reserve_symmetries(self, area_id: AreaId) -> dict[ThermalId, ReserveSymmetries]:
        return self._adaptee.get_thermal_reserve_symmetries(area_id)

    @override
    def get_st_storage_reserve_certifications(self, area_id: AreaId) -> StorageReserveCertificationMapping:
        return self._adaptee.get_st_storage_reserve_certifications(area_id)

    @override
    def get_all_st_storage_reserve_certifications(self) -> dict[AreaId, StorageReserveCertificationMapping]:
        return self._adaptee.get_all_st_storage_reserve_certifications()

    @override
    def get_hydro_reserve_certifications(self, area_id: AreaId) -> HydroReserveCertificationMapping:
        return self._adaptee.get_hydro_reserve_certifications(area_id)

    @override
    def get_all_hydro_reserve_certifications(self) -> dict[AreaId, HydroReserveCertificationMapping]:
        return self._adaptee.get_all_hydro_reserve_certifications()

    @override
    def get_hydro_reserve_symmetries(self, area_id: AreaId) -> ReserveSymmetries:
        return self._adaptee.get_hydro_reserve_symmetries(area_id)

    @override
    def get_all_hydro_reserve_symmetries(self) -> HydroReserveSymmetriesMapping:
        return self._adaptee.get_all_hydro_reserve_symmetries()

    @override
    def get_library(self) -> GemsLibrary | None:
        return self._adaptee.get_library()

    @override
    def get_components(self) -> list[GemsComponent]:
        return self._adaptee.get_components()

    @override
    def does_component_parameter_exist(self, component_id: str, parameter_id: str) -> bool:
        return self._adaptee.does_component_parameter_exist(component_id, parameter_id)

    @override
    def are_parameter_flags_valid(
        self, component_id: str, parameter_id: str, time_dependent: bool, scenario_dependent: bool
    ) -> bool:
        return self._adaptee.are_parameter_flags_valid(component_id, parameter_id, time_dependent, scenario_dependent)

    @override
    def get_parameter_series(self, component_id: str, parameter_id: str) -> pl.DataFrame:
        return self._adaptee.get_parameter_series(component_id, parameter_id)

    @override
    def get_system(self) -> GemsSystem | None:
        return self._adaptee.get_system()

    @override
    def get_taxonomy(self) -> GemsTaxonomy | None:
        return self._adaptee.get_taxonomy()

    @override
    def get_gems_scenario_builder(self) -> GemsScenarioBuilder | None:
        return self._adaptee.get_gems_scenario_builder()

    @override
    def get_scenario_from_gems_scenario_builder(self, scenario_group: GemsId) -> GemsScBuilderMappings:
        return self._adaptee.get_scenario_from_gems_scenario_builder(scenario_group)

    @override
    def scenario_exists_in_gems_scenario_builder(self, scenario_group: GemsId) -> bool:
        return self._adaptee.scenario_exists_in_gems_scenario_builder(scenario_group)

    @override
    def get_catalogs(self) -> list[GemsCatalog]:
        return self._adaptee.get_catalogs()

    @override
    def get_gems_calendar(self) -> GemsCalendar | None:
        return self._adaptee.get_gems_calendar()

    @override
    def get_optim_config(self) -> GemsOptimConfig | None:
        return self._adaptee.get_optim_config()

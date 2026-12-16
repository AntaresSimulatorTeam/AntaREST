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

import copy
from dataclasses import dataclass

from antares.study.version import StudyVersion

from antarest.blobstore.service import IBlobService
from antarest.core.model import JSON
from antarest.matrixstore.service import ISimpleMatrixService
from antarest.study.storage.variantstudy.business.matrix_constants_generator import GeneratorMatrixConstants
from antarest.study.storage.variantstudy.model.command.common import CommandName
from antarest.study.storage.variantstudy.model.command.convert_hydro_pmax import ConvertHydroPmax
from antarest.study.storage.variantstudy.model.command.convert_hydro_rule_curves import ConvertHydroRuleCurves
from antarest.study.storage.variantstudy.model.command.create_area import CreateArea
from antarest.study.storage.variantstudy.model.command.create_binding_constraint import CreateBindingConstraint
from antarest.study.storage.variantstudy.model.command.create_cluster import CreateCluster
from antarest.study.storage.variantstudy.model.command.create_district import CreateDistrict
from antarest.study.storage.variantstudy.model.command.create_gems_model import CreateGemsModel
from antarest.study.storage.variantstudy.model.command.create_gems_scenario import CreateGemsScenario
from antarest.study.storage.variantstudy.model.command.create_layer import CreateLayer
from antarest.study.storage.variantstudy.model.command.create_link import CreateLink
from antarest.study.storage.variantstudy.model.command.create_renewables_cluster import CreateRenewablesCluster
from antarest.study.storage.variantstudy.model.command.create_reserve_definition import CreateReserveDefinition
from antarest.study.storage.variantstudy.model.command.create_st_storage import CreateSTStorage
from antarest.study.storage.variantstudy.model.command.create_st_storage_constraints import (
    CreateSTStorageAdditionalConstraints,
)
from antarest.study.storage.variantstudy.model.command.create_xpansion_candidate import CreateXpansionCandidate
from antarest.study.storage.variantstudy.model.command.create_xpansion_configuration import CreateXpansionConfiguration
from antarest.study.storage.variantstudy.model.command.create_xpansion_constraint import CreateXpansionConstraint
from antarest.study.storage.variantstudy.model.command.create_xpansion_matrix import (
    CreateXpansionCapacity,
    CreateXpansionWeight,
)
from antarest.study.storage.variantstudy.model.command.generate_thermal_cluster_timeseries import (
    GenerateThermalClusterTimeSeries,
)
from antarest.study.storage.variantstudy.model.command.icommand import ICommand
from antarest.study.storage.variantstudy.model.command.remove_area import RemoveArea
from antarest.study.storage.variantstudy.model.command.remove_cluster import RemoveCluster
from antarest.study.storage.variantstudy.model.command.remove_district import RemoveDistrict
from antarest.study.storage.variantstudy.model.command.remove_gems_scenario import RemoveGemsScenario
from antarest.study.storage.variantstudy.model.command.remove_layer import RemoveLayer
from antarest.study.storage.variantstudy.model.command.remove_link import RemoveLink
from antarest.study.storage.variantstudy.model.command.remove_multiple_binding_constraints import (
    RemoveMultipleBindingConstraints,
)
from antarest.study.storage.variantstudy.model.command.remove_multiple_storage_constraints import (
    RemoveMultipleSTStorageConstraints,
)
from antarest.study.storage.variantstudy.model.command.remove_renewables_cluster import RemoveRenewablesCluster
from antarest.study.storage.variantstudy.model.command.remove_reserve_definitions import RemoveReserveDefinitions
from antarest.study.storage.variantstudy.model.command.remove_st_storage import RemoveSTStorage
from antarest.study.storage.variantstudy.model.command.remove_user_resource import RemoveUserResource
from antarest.study.storage.variantstudy.model.command.remove_xpansion_candidate import RemoveXpansionCandidate
from antarest.study.storage.variantstudy.model.command.remove_xpansion_configuration import RemoveXpansionConfiguration
from antarest.study.storage.variantstudy.model.command.remove_xpansion_resource import RemoveXpansionResource
from antarest.study.storage.variantstudy.model.command.replace_comments import ReplaceComments
from antarest.study.storage.variantstudy.model.command.replace_gems_component_parameter_matrix import (
    ReplaceGemsComponentParameterMatrix,
)
from antarest.study.storage.variantstudy.model.command.replace_hydro_allocation import ReplaceHydroAllocation
from antarest.study.storage.variantstudy.model.command.replace_hydro_correlation import ReplaceHydroCorrelation
from antarest.study.storage.variantstudy.model.command.replace_hydro_reserve_certifications import (
    ReplaceHydroReserveCertifications,
)
from antarest.study.storage.variantstudy.model.command.replace_hydro_reserve_symmetries import (
    ReplaceHydroReserveSymmetries,
)
from antarest.study.storage.variantstudy.model.command.replace_layer_areas import ReplaceLayerAreas
from antarest.study.storage.variantstudy.model.command.replace_matrix import ReplaceMatrix
from antarest.study.storage.variantstudy.model.command.replace_st_storage_reserve_certifications import (
    ReplaceStStorageReserveCertifications,
)
from antarest.study.storage.variantstudy.model.command.replace_st_storage_reserve_symmetries import (
    ReplaceStStorageReserveSymmetries,
)
from antarest.study.storage.variantstudy.model.command.replace_thermal_reserve_certifications import (
    ReplaceThermalReserveCertifications,
)
from antarest.study.storage.variantstudy.model.command.replace_thermal_reserve_symmetries import (
    ReplaceThermalReserveSymmetries,
)
from antarest.study.storage.variantstudy.model.command.replace_user_resource import ReplaceUserResource
from antarest.study.storage.variantstudy.model.command.replace_xpansion_adequacy_criterion import (
    ReplaceXpansionAdequacyCriterion,
)
from antarest.study.storage.variantstudy.model.command.replace_xpansion_candidate import (
    ReplaceXpansionCandidate,
)
from antarest.study.storage.variantstudy.model.command.update_adequacy_patch_parameters import (
    UpdateAdequacyPatchParameters,
)
from antarest.study.storage.variantstudy.model.command.update_advanced_parameters import UpdateAdvancedParameters
from antarest.study.storage.variantstudy.model.command.update_area_ui import UpdateAreaUI
from antarest.study.storage.variantstudy.model.command.update_areas_properties import UpdateAreasProperties
from antarest.study.storage.variantstudy.model.command.update_binding_constraint import UpdateBindingConstraint
from antarest.study.storage.variantstudy.model.command.update_binding_constraints import UpdateBindingConstraints
from antarest.study.storage.variantstudy.model.command.update_config import UpdateConfig
from antarest.study.storage.variantstudy.model.command.update_district import UpdateDistrict
from antarest.study.storage.variantstudy.model.command.update_gems_model import UpdateGemsModel
from antarest.study.storage.variantstudy.model.command.update_gems_scenario import UpdateGemsScenario
from antarest.study.storage.variantstudy.model.command.update_general_config import UpdateGeneralConfig
from antarest.study.storage.variantstudy.model.command.update_hydro_management import UpdateHydroManagement
from antarest.study.storage.variantstudy.model.command.update_inflow_structure import UpdateInflowStructure
from antarest.study.storage.variantstudy.model.command.update_layer import UpdateLayer
from antarest.study.storage.variantstudy.model.command.update_link import UpdateLink
from antarest.study.storage.variantstudy.model.command.update_optimization_preferences import (
    UpdateOptimizationPreferences,
)
from antarest.study.storage.variantstudy.model.command.update_playlist import UpdatePlaylist
from antarest.study.storage.variantstudy.model.command.update_raw_file import UpdateRawFile
from antarest.study.storage.variantstudy.model.command.update_renewables_clusters import UpdateRenewablesClusters
from antarest.study.storage.variantstudy.model.command.update_reserve_definitions import UpdateReserveDefinitions
from antarest.study.storage.variantstudy.model.command.update_reserves_global_parameters import (
    UpdateReservesGlobalParameters,
)
from antarest.study.storage.variantstudy.model.command.update_scenario_builder import UpdateScenarioBuilder
from antarest.study.storage.variantstudy.model.command.update_st_storage_additional_constraints import (
    UpdateSTStorageAdditionalConstraints,
)
from antarest.study.storage.variantstudy.model.command.update_st_storages import UpdateSTStorages
from antarest.study.storage.variantstudy.model.command.update_thematic_trimming import UpdateThematicTrimming
from antarest.study.storage.variantstudy.model.command.update_thermal_clusters import UpdateThermalClusters
from antarest.study.storage.variantstudy.model.command.update_timeseries_config import UpdateTimeSeriesConfig
from antarest.study.storage.variantstudy.model.command.update_xpansion_settings import UpdateXpansionSettings
from antarest.study.storage.variantstudy.model.command_context import CommandContext
from antarest.study.storage.variantstudy.model.model import CommandDTO

COMMAND_MAPPING: dict[str, type[ICommand]] = {
    CommandName.CREATE_AREA.value: CreateArea,
    CommandName.UPDATE_AREAS_PROPERTIES.value: UpdateAreasProperties,
    CommandName.UPDATE_AREA_UI.value: UpdateAreaUI,
    CommandName.REMOVE_AREA.value: RemoveArea,
    CommandName.CREATE_LAYER.value: CreateLayer,
    CommandName.REMOVE_LAYER.value: RemoveLayer,
    CommandName.UPDATE_LAYER.value: UpdateLayer,
    CommandName.REPLACE_LAYER_AREAS.value: ReplaceLayerAreas,
    CommandName.CREATE_DISTRICT.value: CreateDistrict,
    CommandName.REMOVE_DISTRICT.value: RemoveDistrict,
    CommandName.CREATE_LINK.value: CreateLink,
    CommandName.UPDATE_LINK.value: UpdateLink,
    CommandName.UPDATE_GENERAL_CONFIG.value: UpdateGeneralConfig,
    CommandName.REMOVE_LINK.value: RemoveLink,
    CommandName.CREATE_BINDING_CONSTRAINT.value: CreateBindingConstraint,
    CommandName.UPDATE_BINDING_CONSTRAINT.value: UpdateBindingConstraint,
    CommandName.UPDATE_BINDING_CONSTRAINTS.value: UpdateBindingConstraints,
    CommandName.REMOVE_BINDING_CONSTRAINT.value: RemoveMultipleBindingConstraints,
    CommandName.REMOVE_MULTIPLE_BINDING_CONSTRAINTS.value: RemoveMultipleBindingConstraints,
    CommandName.CREATE_THERMAL_CLUSTER.value: CreateCluster,
    CommandName.REMOVE_THERMAL_CLUSTER.value: RemoveCluster,
    CommandName.UPDATE_THERMAL_CLUSTERS.value: UpdateThermalClusters,
    CommandName.CREATE_RENEWABLES_CLUSTER.value: CreateRenewablesCluster,
    CommandName.REMOVE_RENEWABLES_CLUSTER.value: RemoveRenewablesCluster,
    CommandName.UPDATE_RENEWABLES_CLUSTERS.value: UpdateRenewablesClusters,
    CommandName.CREATE_ST_STORAGE.value: CreateSTStorage,
    CommandName.REMOVE_ST_STORAGE.value: RemoveSTStorage,
    CommandName.UPDATE_ST_STORAGES.value: UpdateSTStorages,
    CommandName.UPDATE_HYDRO_PROPERTIES.value: UpdateHydroManagement,
    CommandName.UPDATE_INFLOW_STRUCTURE.value: UpdateInflowStructure,
    CommandName.REPLACE_MATRIX.value: ReplaceMatrix,
    CommandName.UPDATE_CONFIG.value: UpdateConfig,
    CommandName.UPDATE_COMMENTS.value: ReplaceComments,
    CommandName.REPLACE_COMMENTS.value: ReplaceComments,
    CommandName.UPDATE_FILE.value: UpdateRawFile,
    CommandName.UPDATE_DISTRICT.value: UpdateDistrict,
    CommandName.UPDATE_PLAYLIST.value: UpdatePlaylist,
    CommandName.UPDATE_SCENARIO_BUILDER.value: UpdateScenarioBuilder,
    CommandName.GENERATE_THERMAL_CLUSTER_TIMESERIES.value: GenerateThermalClusterTimeSeries,
    CommandName.REMOVE_USER_RESOURCE.value: RemoveUserResource,
    CommandName.CREATE_XPANSION_CANDIDATE.value: CreateXpansionCandidate,
    CommandName.REPLACE_XPANSION_CANDIDATE.value: ReplaceXpansionCandidate,
    CommandName.REMOVE_XPANSION_CANDIDATE.value: RemoveXpansionCandidate,
    CommandName.REMOVE_XPANSION_CONFIGURATION.value: RemoveXpansionConfiguration,
    CommandName.CREATE_XPANSION_CONFIGURATION.value: CreateXpansionConfiguration,
    CommandName.REMOVE_XPANSION_RESOURCE.value: RemoveXpansionResource,
    CommandName.CREATE_XPANSION_CAPACITY.value: CreateXpansionCapacity,
    CommandName.CREATE_XPANSION_WEIGHT.value: CreateXpansionWeight,
    CommandName.CREATE_XPANSION_CONSTRAINT.value: CreateXpansionConstraint,
    CommandName.UPDATE_XPANSION_SETTINGS.value: UpdateXpansionSettings,
    CommandName.REPLACE_XPANSION_ADEQUACY_CRITERION.value: ReplaceXpansionAdequacyCriterion,
    CommandName.UPDATE_OPTIMIZATION_PREFERENCES.value: UpdateOptimizationPreferences,
    CommandName.UPDATE_ADVANCED_PARAMETERS.value: UpdateAdvancedParameters,
    CommandName.CREATE_ST_STORAGE_ADDITIONAL_CONSTRAINTS.value: CreateSTStorageAdditionalConstraints,
    CommandName.UPDATE_ST_STORAGE_ADDITIONAL_CONSTRAINTS.value: UpdateSTStorageAdditionalConstraints,
    CommandName.REMOVE_MULTIPLE_ST_STORAGE_ADDITIONAL_CONSTRAINTS.value: RemoveMultipleSTStorageConstraints,
    CommandName.UPDATE_THEMATIC_TRIMMING.value: UpdateThematicTrimming,
    CommandName.UPDATE_ADEQUACY_PATCH_PARAMETERS.value: UpdateAdequacyPatchParameters,
    CommandName.UPDATE_TIMESERIES_CONFIG.value: UpdateTimeSeriesConfig,
    CommandName.REPLACE_HYDRO_ALLOCATION.value: ReplaceHydroAllocation,
    CommandName.REPLACE_HYDRO_CORRELATION.value: ReplaceHydroCorrelation,
    CommandName.CONVERT_HYDRO_PMAX.value: ConvertHydroPmax,
    CommandName.CONVERT_HYDRO_RULE_CURVES.value: ConvertHydroRuleCurves,
    CommandName.CREATE_USER_RESOURCE.value: ReplaceUserResource,
    CommandName.REPLACE_USER_RESOURCE.value: ReplaceUserResource,
    CommandName.UPDATE_RESERVES_GLOBAL_PARAMETERS.value: UpdateReservesGlobalParameters,
    CommandName.CREATE_RESERVE_DEFINITION.value: CreateReserveDefinition,
    CommandName.UPDATE_RESERVE_DEFINITIONS.value: UpdateReserveDefinitions,
    CommandName.REMOVE_RESERVE_DEFINITIONS.value: RemoveReserveDefinitions,
    CommandName.REPLACE_THERMAL_RESERVE_SYMMETRIES.value: ReplaceThermalReserveSymmetries,
    CommandName.REPLACE_THERMAL_RESERVE_CERTIFICATIONS.value: ReplaceThermalReserveCertifications,
    CommandName.REPLACE_ST_STORAGE_RESERVE_SYMMETRIES.value: ReplaceStStorageReserveSymmetries,
    CommandName.REPLACE_ST_STORAGE_RESERVE_CERTIFICATIONS.value: ReplaceStStorageReserveCertifications,
    CommandName.REPLACE_HYDRO_RESERVE_CERTIFICATIONS.value: ReplaceHydroReserveCertifications,
    CommandName.REPLACE_HYDRO_RESERVE_SYMMETRIES.value: ReplaceHydroReserveSymmetries,
    CommandName.CREATE_GEMS_SCENARIO.value: CreateGemsScenario,
    CommandName.UPDATE_GEMS_SCENARIO.value: UpdateGemsScenario,
    CommandName.REMOVE_GEMS_SCENARIO.value: RemoveGemsScenario,
    CommandName.REPLACE_GEMS_PARAMETER_MATRIX.value: ReplaceGemsComponentParameterMatrix,
    CommandName.CREATE_GEMS_MODEL.value: CreateGemsModel,
    CommandName.UPDATE_GEMS_MODEL.value: UpdateGemsModel,
}


@dataclass(frozen=True)
class CommandValidationContext:
    version: int


class CommandFactory:
    """
    Service to convert CommendDTO to Command
    """

    def __init__(
        self,
        generator_matrix_constants: GeneratorMatrixConstants,
        matrix_service: ISimpleMatrixService,
        blob_service: IBlobService,
    ):
        self.command_context = CommandContext(
            generator_matrix_constants=generator_matrix_constants,
            matrix_service=matrix_service,
            blob_service=blob_service,
        )

    def _to_single_command(
        self, action: str, args: JSON, version: int, study_version: StudyVersion, command_id: str | None
    ) -> ICommand:
        """Convert a single CommandDTO to ICommand."""
        if action in COMMAND_MAPPING:
            command_class = COMMAND_MAPPING[action]
            data = copy.deepcopy(args)
            data.update(
                {
                    "command_context": self.command_context,
                    "command_id": command_id,
                    "study_version": study_version,
                }
            )
            return command_class.model_validate(data, context=CommandValidationContext(version=version))
        raise NotImplementedError(action)

    def to_command(self, command_dto: CommandDTO) -> list[ICommand]:
        """
        Convert a CommandDTO to a list of ICommand.

        Args:
            command_dto: The CommandDTO to convert.

        Returns:
            List: A list of ICommand instances.

        Raises:
            NotImplementedError: If the argument type is not implemented.
        """
        args = command_dto.args
        if isinstance(args, dict):
            return [
                self._to_single_command(
                    command_dto.action, args, command_dto.version, command_dto.study_version, command_dto.id
                )
            ]
        elif isinstance(args, list):
            return [
                self._to_single_command(
                    command_dto.action,
                    copy.deepcopy(argument),
                    command_dto.version,
                    command_dto.study_version,
                    command_dto.id,
                )
                for argument in args
            ]
        raise NotImplementedError()

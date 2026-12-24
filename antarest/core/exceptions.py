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
from collections.abc import Collection, Sequence
from http import HTTPStatus

from fastapi.exceptions import HTTPException
from typing_extensions import override

DEFAULT_LAYER_NAME = "All"


class ShouldNotHappenException(Exception):
    pass


class MustNotModifyOutputException(Exception):
    def __init__(self, file_name: str) -> None:
        msg = f"Should not modify output file {file_name}"
        super().__init__(msg)


# ============================================================
# Exceptions related to the study configuration (`.ini` files)
# ============================================================

# Naming convention for exceptions related to the study configuration:
#
# | Topic         | NotFound (404)        | Duplicate (409)        | Invalid (422)        |
# |---------------|-----------------------|------------------------|----------------------|
# | ConfigFile    | ConfigFileNotFound    | N/A                    | InvalidConfigFile    |
# | ConfigSection | ConfigSectionNotFound | DuplicateConfigSection | InvalidConfigSection |
# | ConfigOption  | ConfigOptionNotFound  | DuplicateConfigOption  | InvalidConfigOption  |
# | Matrix        | MatrixNotFound        | DuplicateMatrix        | InvalidMatrix        |


THERMAL_CLUSTER = "thermal cluster"
RENEWABLE_CLUSTER = "renewable cluster"
SHORT_TERM_STORAGE = "short-term storage"

# ============================================================
# NotFound (404)
# ============================================================

_match_input_path = re.compile(r"input(?:/[\w*-]+)+").fullmatch


class ConfigFileNotFound(HTTPException):
    """
    Exception raised when a configuration file is not found (404 Not Found).

    Notes:
        The study ID is not provided because it is implicit.

    Attributes:
        path: Path of the missing file(s) relative to the study directory.
        area_ids: Sequence of area IDs for which the file(s) is/are missing.
    """

    object_name = ""
    """Name of the object that is not found: thermal, renewables, etc."""

    def __init__(self, path: str, *area_ids: str):
        assert _match_input_path(path), f"Invalid path: '{path}'"
        self.path = path
        self.area_ids = area_ids
        ids = ", ".join(f"'{a}'" for a in area_ids)
        detail = {
            0: f"Path '{path}' not found",
            1: f"Path '{path}' not found for area {ids}",
            2: f"Path '{path}' not found for areas {ids}",
        }[min(len(area_ids), 2)]
        if self.object_name:
            detail = f"{self.object_name.title()} {detail}"
        super().__init__(HTTPStatus.NOT_FOUND, detail)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class ThermalClusterConfigNotFound(ConfigFileNotFound):
    """Configuration for thermal cluster is not found (404 Not Found)"""

    object_name = THERMAL_CLUSTER


class RenewableClusterConfigNotFound(ConfigFileNotFound):
    """Configuration for renewable cluster is not found (404 Not Found)"""

    object_name = RENEWABLE_CLUSTER


class DistrictConfigNotFound(HTTPException):
    """Configuration for district is not found (404 Not Found)"""

    def __init__(self, path: str):
        msg = f"District config path '{path}' not found"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class STStorageConfigNotFound(ConfigFileNotFound):
    """Configuration for short-term storage is not found (404 Not Found)"""

    object_name = SHORT_TERM_STORAGE


class ClusterNotFound(HTTPException):
    object_name = ""

    def __init__(self, area_id: str, cluster_id: str):
        msg = f"{self.object_name} '{cluster_id}' not found in area '{area_id}'"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class ThermalClusterNotFound(ClusterNotFound):
    """Thermal cluster is not found (404 Not Found)"""

    object_name = "Thermal cluster"


class RenewableClusterNotFound(ClusterNotFound):
    """Renewable cluster is not found (404 Not Found)"""

    object_name = "Renewable cluster"


class STStorageNotFound(ClusterNotFound):
    """Short-term storage is not found (404 Not Found)"""

    object_name = "Short-term storage"


class ReserveDefinitionNotFound(HTTPException):
    """Reserve definition is not found (404 Not Found)"""

    def __init__(self, area_id: str, reserve_id: str):
        msg = f"Reserve definition '{reserve_id}' not found in area '{area_id}'"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class ReserveDefinitionsNotFound(HTTPException):
    def __init__(self, invalid_reserve_ids: dict[str, set[str]]):
        msg = f"Reserve definitions not found: {invalid_reserve_ids}"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


# ============================================================
# Duplicate (409)
# ============================================================


class DuplicateConfigSection(HTTPException):
    """
    Exception raised when a configuration section is duplicated (409 Conflict).

    Notes:
        The study ID is not provided because it is implicit.

    Attributes:
        area_id: ID of the area in which the section is duplicated.
        duplicates: Sequence of duplicated IDs.
    """

    object_name = ""
    """Name of the object that is duplicated: thermal, renewables, etc."""

    def __init__(self, area_id: str, *duplicates: str):
        self.area_id = area_id
        self.duplicates = duplicates
        ids = ", ".join(f"'{a}'" for a in duplicates)
        detail = {
            0: f"Duplicates found in '{area_id}'",
            1: f"Duplicate found in '{area_id}': {ids}",
            2: f"Duplicates found in '{area_id}': {ids}",
        }[min(len(duplicates), 2)]
        if self.object_name:
            detail = f"{self.object_name.title()} {detail}"
        super().__init__(HTTPStatus.CONFLICT, detail)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class DuplicateThermalCluster(DuplicateConfigSection):
    """Duplicate Thermal cluster (409 Conflict)"""

    object_name = THERMAL_CLUSTER


class DuplicateRenewableCluster(DuplicateConfigSection):
    """Duplicate Renewable cluster (409 Conflict)"""

    object_name = RENEWABLE_CLUSTER


class DuplicateSTStorage(DuplicateConfigSection):
    """Duplicate Short-term storage (409 Conflict)"""

    object_name = SHORT_TERM_STORAGE


class ReservedReserveDefinitionId(HTTPException):
    """Reserve definition id is reserved (422 Unprocessable Entity)"""

    def __init__(self, id_: str) -> None:
        super().__init__(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            f"Reserve definition id '{id_}' is reserved",
        )


class StudyNotFoundError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class VariantGenerationError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.EXPECTATION_FAILED, message)


class VariantGenerationTimeoutError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.REQUEST_TIMEOUT, message)


class NoParentStudyError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class CommandNotFoundError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class CommandNotValid(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.EXPECTATION_FAILED, message)


class CommandApplicationError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.INTERNAL_SERVER_ERROR, message)


class StudyValidationError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class LinkValidationError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class LinkNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class LinksNotFound(HTTPException):
    def __init__(self, *link_ids: str) -> None:
        ids = ", ".join(f"'{link}'" for link in link_ids)
        super().__init__(HTTPStatus.NOT_FOUND, f"Links are not found: {ids}")


class VariantStudyParentNotValid(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class NotAManagedStudyException(HTTPException):
    def __init__(self, uuid: str) -> None:
        super().__init__(
            HTTPStatus.UNPROCESSABLE_ENTITY,
            f"Study {uuid} is not managed",
        )


class TaskAlreadyRunning(HTTPException):
    def __init__(self) -> None:
        super().__init__(HTTPStatus.EXPECTATION_FAILED, "Task is already running")


class StudyDeletionNotAllowed(HTTPException):
    def __init__(self, uuid: str, message: str | None = None) -> None:
        msg = f"Study {uuid} (not managed) is not allowed to be deleted"
        if message:
            msg += f"\n{message}"
        super().__init__(
            HTTPStatus.FORBIDDEN,
            msg,
        )


class StudyVariantUpgradeError(HTTPException):
    def __init__(self, is_variant: bool) -> None:
        if is_variant:
            super().__init__(
                HTTPStatus.EXPECTATION_FAILED,
                "Upgrade not supported for variant study",
            )
        else:
            super().__init__(HTTPStatus.EXPECTATION_FAILED, "Upgrade not supported for parent of variants")


class ResourceDeletionNotAllowed(HTTPException):
    """
    Exception raised when deleting a file or a folder which isn't inside the 'User' folder.
    """

    def __init__(self, message: str) -> None:
        msg = f"Resource deletion failed because {message}"
        super().__init__(HTTPStatus.FORBIDDEN, msg)


class ResourceCreationNotAllowed(HTTPException):
    """
    Exception raised when creating a resource which isn't inside the 'User' folder.
    """

    def __init__(self, message: str) -> None:
        msg = f"Resource creation failed because {message}"
        super().__init__(HTTPStatus.FORBIDDEN, msg)


class ReferencedObjectDeletionNotAllowed(HTTPException):
    """
    Exception raised when an object is not allowed to be deleted because it is referenced inside some binding constraints.
    Possible objects are: areas, links or thermal clusters.
    """

    def __init__(self, object_id: str, binding_ids: Sequence[str], *, object_type: str) -> None:
        """
        Initialize the exception.

        Args:
            object_id: ID of the object that is not allowed to be deleted.
            binding_ids: Binding constraints IDs that reference the object.
            object_type: Type of the object that is not allowed to be deleted: area, link or thermal cluster.
        """
        max_count = 10
        first_bcs_ids = ",\n".join(f"{i}- '{bc}'" for i, bc in enumerate(binding_ids[:max_count], 1))
        and_more = f",\nand {len(binding_ids) - max_count} more..." if len(binding_ids) > max_count else "."
        message = (
            f"{object_type} '{object_id}' is not allowed to be deleted, because it is referenced"
            f" in the following binding constraints:\n{first_bcs_ids}{and_more}"
        )
        super().__init__(HTTPStatus.FORBIDDEN, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class UnsupportedStudyVersion(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class UnsupportedOperationOnArchivedStudy(HTTPException):
    def __init__(self, uuid: str) -> None:
        super().__init__(
            HTTPStatus.BAD_REQUEST,
            f"Study {uuid} is archived",
        )


class BadOutputError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class OutputNotFound(HTTPException):
    """
    Exception raised when an output is not found in the study results directory.
    """

    def __init__(self, output_id: str) -> None:
        message = f"Output '{output_id}' not found"
        super().__init__(HTTPStatus.NOT_FOUND, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class OutputAlreadyArchived(HTTPException):
    """
    Exception raised when a user wants to archive an output which is already archived.
    """

    def __init__(self, output_id: str) -> None:
        message = f"Output '{output_id}' is already archived"
        super().__init__(HTTPStatus.EXPECTATION_FAILED, message)


class UnsupportedOperationOnArchivedOutput(HTTPException):
    """
    Exception raised when a user wants to access the content of an archived output.
    """

    def __init__(self, output_id: str) -> None:
        message = f"Output '{output_id}' is archived"
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class OutputAlreadyUnarchived(HTTPException):
    """
    Exception raised when a user wants to unarchive an output which is already unarchived.
    """

    def __init__(self, output_id: str) -> None:
        message = f"Output '{output_id}' is already unarchived"
        super().__init__(HTTPStatus.EXPECTATION_FAILED, message)


class OutputAlreadyExists(HTTPException):
    """
    Exception raised when a user wants to import an output which already exists.
    """

    def __init__(self, output_id: str) -> None:
        message = f"Output '{output_id}' already exists"
        super().__init__(HTTPStatus.CONFLICT, message)


class OutputSubFolderNotFound(HTTPException):
    """
    Exception raised when an output sub folders do not exist
    """

    def __init__(self, output_id: str, relpath: str) -> None:
        message = f"The output '{output_id}' sub-folder '{relpath}' does not exist"
        super().__init__(HTTPStatus.NOT_FOUND, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class OutputFileNotFound(HTTPException):
    """
    Exception raised when a file does not exist inside an output
    """

    def __init__(self, output_id: str, path: str) -> None:
        message = f"The output '{output_id}' file '{path}' does not exist"
        super().__init__(HTTPStatus.NOT_FOUND, message)


class OutputGemsViewsNotFound(HTTPException):
    """
    Exception raised when an output does not contain any GEMS views
    """

    def __init__(self, output_id: str) -> None:
        message = f"The output '{output_id}' does not contain GEMS views"
        super().__init__(HTTPStatus.NOT_FOUND, message)


class InvalidOutputConversionRequest(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsViewsNotMaterialized(HTTPException):
    """
    Exception raised when the GEMS views of an output are read before being materialized.
    """

    def __init__(self, output_id: str) -> None:
        message = f"The GEMS views of output '{output_id}' are not materialized yet"
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsViewNotFound(HTTPException):
    """
    Exception raised when an output has no GEMS view with this id.
    """

    def __init__(self, output_id: str, view_id: str) -> None:
        message = f"View '{view_id}' not found in output '{output_id}'"
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsViewMatrixNotFound(HTTPException):
    """
    Exception raised when a GEMS view has no such aggregation pattern, location or file.
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class InvalidGemsViewData(HTTPException):
    """
    Exception raised when a GEMS view file is unreadable or invalid.
    """

    def __init__(self, file_name: str, reason: str) -> None:
        message = f"Invalid GEMS view file '{file_name}': {reason}"
        super().__init__(HTTPStatus.INTERNAL_SERVER_ERROR, message)


class InvalidGemsVariablesRequest(HTTPException):
    """
    Exception raised when a GEMS `/variables-views` endpoint was called with an incoherent request.
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.EXPECTATION_FAILED, message)


class BadZipBinary(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, message)


class IncorrectPathError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class UrlNotMatchJsonDataError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class WritingInsideZippedFileException(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class BindingConstraintNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class BindingConstraintsNotFound(HTTPException):
    def __init__(self, *bc_ids: str) -> None:
        ids = ", ".join(f"'{bc}'" for bc in bc_ids)
        super().__init__(HTTPStatus.NOT_FOUND, f"Binding constraints are not found: {ids}")


class DuplicateConstraintName(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class InvalidConstraintName(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class InvalidFieldForVersionError(HTTPException, ValueError):
    def __init__(self, message: str) -> None:
        HTTPException.__init__(self, HTTPStatus.UNPROCESSABLE_ENTITY, message)


class MCRootNotHandled(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class MatrixWidthMismatchError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class WrongMatrixHeightError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class MatrixImportFailed(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class FileImportFailed(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class ConstraintTermNotFound(HTTPException):
    """
    Exception raised when a constraint term is not found.
    """

    def __init__(self, binding_constraint_id: str, *ids: str) -> None:
        count = len(ids)
        id_enum = ", ".join(f"'{term}'" for term in ids)
        message = {
            0: f"Constraint terms not found in BC '{binding_constraint_id}'",
            1: f"Constraint term {id_enum} not found in BC '{binding_constraint_id}'",
            2: f"Constraint terms {id_enum} not found in BC '{binding_constraint_id}'",
        }[min(count, 2)]
        super().__init__(HTTPStatus.NOT_FOUND, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class DuplicateConstraintTerm(HTTPException):
    """
    Exception raised when an attempt is made to create a constraint term which already exists.
    """

    def __init__(self, binding_constraint_id: str, *ids: str) -> None:
        count = len(ids)
        id_enum = ", ".join(f"'{term}'" for term in ids)
        message = {
            0: f"Constraint terms already exist in BC '{binding_constraint_id}'",
            1: f"Constraint term {id_enum} already exists in BC '{binding_constraint_id}'",
            2: f"Constraint terms {id_enum} already exist in BC '{binding_constraint_id}'",
        }[min(count, 2)]
        super().__init__(HTTPStatus.CONFLICT, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class InvalidConstraintTerm(HTTPException):
    """
    Exception raised when a constraint term is not correctly specified (no term data).
    """

    def __init__(
        self,
        term_id: str,
        reason: str,
        binding_constraint_id: str | None = None,
    ) -> None:
        message = f"Invalid constraint term {term_id}"
        if binding_constraint_id:
            message += f" for binding constraint '{binding_constraint_id}'"
        message += f" {reason}"
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)

    @override
    def __str__(self) -> str:
        """Return a string representation of the exception."""
        return self.detail


class LayerNotFound(HTTPException):
    def __init__(self, layer_id: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, f"Layer is not found: '{layer_id}'")


class LayerNotAllowedToBeDeleted(HTTPException):
    def __init__(self, layer_name: str = DEFAULT_LAYER_NAME) -> None:
        super().__init__(
            HTTPStatus.BAD_REQUEST,
            f"You cannot delete the layer: '{layer_name}'",
        )


class UserResourceNotFound(HTTPException):
    def __init__(self, path: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, f"User resources not found: '{path}'")


class UserResourceIsAFolder(HTTPException):
    def __init__(self, path: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, f"User resources '{path}' is a folder. Please provide a file.")


class AreaNotFound(HTTPException):
    def __init__(self, *area_ids: str) -> None:
        count = len(area_ids)
        ids = ", ".join(f"'{a}'" for a in area_ids)
        msg = {
            0: "All areas are found",
            1: f"Area is not found: {ids}",
            2: f"Areas are not found: {ids}",
        }[min(count, 2)]
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class DuplicateAreaName(HTTPException):
    """Exception raised when trying to create an area with an already existing name."""

    def __init__(self, area_name: str) -> None:
        msg = f"Area '{area_name}' already exists and could not be created"
        super().__init__(HTTPStatus.CONFLICT, msg)


class DistrictNotFound(HTTPException):
    def __init__(self, *district_ids: str) -> None:
        count = len(district_ids)
        ids = ", ".join(f"'{a}'" for a in district_ids)
        msg = {
            0: "All districts are found",
            1: f"{count} district is not found: {ids}",
            2: f"{count} districts are not found: {ids}",
        }[min(count, 2)]
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class DistrictAlreadyExist(HTTPException):
    def __init__(self, *district_ids: str):
        count = len(district_ids)
        ids = ", ".join(f"'{a}'" for a in district_ids)
        msg = {
            0: "No district already exist",
            1: f"{count} district already exist: {ids}",
            2: f"{count} districts already exist: {ids}",
        }[min(count, 2)]
        super().__init__(HTTPStatus.CONFLICT, msg)


class BadEditInstructionException(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class CannotAccessInternalWorkspace(HTTPException):
    def __init__(self) -> None:
        super().__init__(
            HTTPStatus.BAD_REQUEST,
            "You cannot scan the default internal workspace",
        )


class ChildNotFoundError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class PathIsAFolderError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class WorkspaceNotFound(HTTPException):
    """
    This will be raised when we try to load a workspace that does not exist
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class ScanDisabled(HTTPException):
    """
    This will be raised when we try to run a scan when we shouldn't
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.FORBIDDEN, message)


class CleanDisabled(HTTPException):
    """
    This will be raised when we try to run a clean when we shouldn't
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.FORBIDDEN, message)


class BadArchiveContent(Exception):
    """
    Exception raised when the archive file is corrupted (or unknown).
    """

    def __init__(self, message: str = "Unsupported archive format") -> None:
        super().__init__(message)


class FolderNotFoundInWorkspace(HTTPException):
    """
    This will be raised when we try to load a folder that does not exist
    """

    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class XpansionConfigurationAlreadyExists(Exception):
    def __init__(self, study_id: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, f"Xpansion configuration already exists for study {study_id}")


class XpansionConfigurationDoesNotExist(HTTPException):
    def __init__(self, study_id: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, f"Xpansion configuration does not exist for study {study_id}")


class FileCurrentlyUsedInSettings(HTTPException):
    def __init__(self, resource_type: str, filename: str) -> None:
        msg = f"The {resource_type} file '{filename}' is still used in the xpansion settings and cannot be deleted"
        super().__init__(HTTPStatus.CONFLICT, msg)


class XpansionFileNotFoundError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class IllegalCharacterInNameError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class CandidateNameIsEmpty(HTTPException):
    def __init__(self) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST)


class WrongLinkFormatError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class BadCandidateFormatError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class CandidateNotFoundError(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class IncorrectArgumentsForCopy(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class StudyImportFailed(HTTPException):
    def __init__(self, study_name: str, reason: str) -> None:
        message = f"Study '{study_name}' could not be imported: {reason}"
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, message)


class ShortTermStorageValuesCoherenceError(HTTPException):
    def __init__(self, storage_id: str, msg: str) -> None:
        message = f"Short term storage '{storage_id}' has incoherent values: {msg}"
        HTTPException.__init__(self, HTTPStatus.UNPROCESSABLE_ENTITY, message)


class UnsupportedOperationOnThisStudyType(HTTPException):
    def __init__(self, uuid: str, operation: str, supported_type: str) -> None:
        msg = f"You cannot {operation} the study '{uuid}'. This is only available for {supported_type} studies."
        super().__init__(HTTPStatus.BAD_REQUEST, msg)


class XpansionCandidateDeletionError(HTTPException):
    def __init__(self, uuid: str, name: str) -> None:
        msg = f"You cannot delete the candidate {name} in study '{uuid}'. It is referenced in the sensitivity config."
        super().__init__(HTTPStatus.BAD_REQUEST, msg)


class DuplicateSTStorageConstraintName(HTTPException):
    def __init__(self, area_id: str, constraint_id: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, f"The constraint '{constraint_id}' already exists in area '{area_id}'")


class STStorageAdditionalConstraintNotFound(HTTPException):
    def __init__(self, area_id: str, constraint_id: str) -> None:
        msg = f"The constraint '{constraint_id}' inside area {area_id} was not found."
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class OutputAggregationError(HTTPException):
    def __init__(self, output_id: str, message: str) -> None:
        msg = f"Could not aggregate output data for output '{output_id}' : {message}."
        super().__init__(HTTPStatus.UNPROCESSABLE_ENTITY, msg)


class ConfigurationError(RuntimeError):
    """
    Raised when some configuration is invalid.
    """


class NotAMatrixError(ValueError):
    def __init__(self, url: list[str]) -> None:
        super().__init__(f"The given url `{url}` does not reference an input matrix")


class OutputVariablesViewError(HTTPException):
    def __init__(self, output_id: str, message: str) -> None:
        msg = f"Could not retrieve variables view for output '{output_id}' : {message}."
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class ThermalClustersNotFound(HTTPException):
    def __init__(self, invalid_thermal_ids: dict[str, set[str]]) -> None:
        msg = f"Thermal clusters not found: {invalid_thermal_ids}"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class RenewableClustersNotFound(HTTPException):
    def __init__(self, invalid_renewable_ids: dict[str, set[str]]) -> None:
        msg = f"Renewable clusters not found: {invalid_renewable_ids}"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class STStoragesNotFound(HTTPException):
    def __init__(self, invalid_sts_ids: dict[str, set[str]]) -> None:
        msg = f"Short-term storages not found: {invalid_sts_ids}"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class SevenZipNotSupportedOnThisMachine(Exception):
    def __init__(self) -> None:
        msg = "7z command line is not supported on this machine. Consider installing it if you want to unarchive these files."
        super().__init__(msg)


class ReserveCertificationNotFound(HTTPException):
    def __init__(self, area_id: str, object_type: str, object_id: str | None, reserve_ids: set[str]):
        target = f"{object_type} '{object_id}'" if object_id else object_type
        msg = f"Certifications for reserve(s) '{reserve_ids}' on {target} not found in area '{area_id}'"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class ReserveCertificationsNotFound(HTTPException):
    def __init__(self, area_id: str, object_type: str):
        msg = f"No {object_type} reserve certifications found in area '{area_id}'"
        super().__init__(HTTPStatus.NOT_FOUND, msg)


class GemsLibraryAlreadyExists(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsLibraryNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsModelNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsModelAlreadyExists(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsSystemAlreadyExists(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsSystemNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsConnectedObjectDeletionNotAllowed(HTTPException):
    """
    Exception raised when a legacy object of a FileSystem study cannot be deleted because GEMS components are
    connected to it: GEMS is unavailable for FileSystem studies, so the connections cannot be removed.
    """

    def __init__(self, object_id: str, component_ids: Collection[str], *, object_type: str) -> None:
        components = ", ".join(f"'{component_id}'" for component_id in component_ids)
        message = (
            f"{object_type} '{object_id}' is not allowed to be deleted, because the following GEMS components"
            f" are connected to it: {components}."
        )
        super().__init__(HTTPStatus.FORBIDDEN, message)


class GemsUnavailableForFileSystemStudies(HTTPException):
    def __init__(self, study_id: str) -> None:
        super().__init__(
            HTTPStatus.METHOD_NOT_ALLOWED,
            f"Gems is unavailable for FileSystem studies, but study {study_id} tried to use it.",
        )


class GemsModelIncorrectlyFormatted(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsSystemIncorrectlyFormatted(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsTaxonomyAlreadyExists(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsCatalogAlreadyExists(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsInvalidConnection(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsScenarioNotFound(HTTPException):
    def __init__(self, scenario_name: str, study_id: str) -> None:
        message = f"Could not find scenario '{scenario_name}' inside gems scenario builder for study {study_id}"
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsScenarioAlreadyExists(HTTPException):
    def __init__(self, scenario_name: str, study_id: str) -> None:
        message = f"Scenario '{scenario_name}' already exists in the gems scenario builder of study {study_id}"
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsInvalidComponents(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsInvalidParameterValue(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsParameterValueIsConstantButShouldNotBe(HTTPException):
    def __init__(self, parameter_id: str, value: float) -> None:
        message = (
            f"Parameter '{parameter_id}' had this constant value: {value} but should be time and/or scenario dependent"
        )
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsParameterValueIsNotConstantButShouldBe(HTTPException):
    def __init__(self, parameter_id: str, value: str) -> None:
        message = f"Parameter '{parameter_id}' had this value: '{value}' but should be constant"
        super().__init__(HTTPStatus.BAD_REQUEST, message)


class GemsParameterNotFound(HTTPException):
    def __init__(self, message: str) -> None:
        super().__init__(HTTPStatus.NOT_FOUND, message)


class GemsTaxonomyNotFound(HTTPException):
    def __init__(self, taxonomy: str, library_id: str, study_id: str) -> None:
        message = f"Taxonomy '{taxonomy}' referenced by library '{library_id}' not found inside study {study_id}"
        super().__init__(HTTPStatus.CONFLICT, message)


class GemsTaxonomyCategoryNotFound(HTTPException):
    def __init__(self, category: str, model_id: str, study_id: str) -> None:
        message = f"Taxonomy category '{category}' of model '{model_id}' not found inside study {study_id}"
        super().__init__(HTTPStatus.CONFLICT, message)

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

from antarest.core.exceptions import AreaNotFound
from antarest.study.business.model.area_properties_model import AreaProperties
from antarest.study.business.model.reserve_certification_model import StorageReserveCertification
from antarest.study.business.model.reserve_definition_model import ReserveDefinition, ReserveDefinitionId, ReserveType
from antarest.study.business.model.reserve_symmetries_model import ReserveSymmetries
from antarest.study.business.model.sts_model import STStorage, initialize_st_storage
from antarest.study.dao.api.study_dao import StudyDao

R1 = ReserveDefinitionId("r1")
R2 = ReserveDefinitionId("r2")
R3 = ReserveDefinitionId("r3")
R4 = ReserveDefinitionId("r4")


def _set_up(dao: StudyDao) -> None:
    # Create 1 area with 2 short-term storages and 4 reserves
    dao.save_areas_with_properties({"fr": AreaProperties()})
    sts1 = STStorage(id="sts1", name="sts1")
    sts2 = STStorage(id="sts2", name="sts2")
    initialize_st_storage(sts1, dao.get_version())
    initialize_st_storage(sts2, dao.get_version())
    dao.save_st_storages({"fr": [sts1, sts2]})
    reserves = []
    for reserve_name in [R1, R2, R3, R4]:
        reserves.append(ReserveDefinition.model_validate({"name": reserve_name, "type": ReserveType.DOWN}))
    dao.save_reserve_definitions({"fr": reserves})


def test_symmetries_and_certifications_do_not_overwrite_each_other(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    _set_up(dao)

    # A storage can only be symmetric on reserves it is certified for, so certify everything sts1 needs first.
    dao.save_st_storage_reserve_certifications(
        {
            "fr": {
                R1: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R2: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R3: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R4: {"sts1": StorageReserveCertification()},
            }
        }
    )

    # Save 2 symmetries. Then 1 certification.
    # As we've removed the certification from `r4` and from `r3` for `sts1`, the relative symmetry should be removed.
    dao.save_st_storage_reserve_symmetries({"fr": {"sts1": [[R1, R2], [R3, R4]], "sts2": [[R1, R3]]}})
    dao.save_st_storage_reserve_certifications(
        {
            "fr": {
                R1: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R2: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R3: {"sts2": StorageReserveCertification()},
            }
        }
    )

    assert dao.get_st_storage_reserve_symmetries("fr") == {"sts1": [[R1, R2]], "sts2": [[R1, R3]]}
    assert dao.get_st_storage_reserve_certifications("fr") == {
        R1: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
        R2: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
        R3: {"sts2": StorageReserveCertification()},
    }

    # Save a new symmetry. Ensures the symmetry writing didn't affect the certification.
    dao.save_st_storage_reserve_symmetries({"fr": {"sts2": [[R1, R2, R3]]}})

    assert dao.get_st_storage_reserve_certifications("fr") == {
        R1: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
        R2: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
        R3: {"sts2": StorageReserveCertification()},
    }
    # The symmetry should also be overwritten by the new value.
    assert dao.get_st_storage_reserve_symmetries("fr") == {"sts2": [[R1, R2, R3]]}


def test_deleting_the_last_reserves_removes_their_symmetries(dao_10_2: StudyDao) -> None:
    # Deleting a reserve cascades on the certifications and on the symmetries referencing it.
    dao = dao_10_2
    _set_up(dao)
    certification = StorageReserveCertification()
    dao.save_st_storage_reserve_certifications({"fr": {R1: {"sts1": certification}, R2: {"sts1": certification}}})
    dao.save_st_storage_reserve_symmetries({"fr": {"sts1": [[R1, R2]]}})

    # Deleting every reserve of the area leaves it without any certification and symmetries.
    dao.delete_reserve_definitions("fr", [R1, R2])

    certifications = dao.get_all_st_storage_reserve_certifications()
    assert certifications == {}

    symmetries = dao.get_st_storage_reserve_symmetries("fr")
    assert symmetries == {}


@pytest.mark.parametrize(
    "symmetries", [{"sts1": [[]]}, {"sts1": []}, {}], ids=["empty-symmetry", "no-symmetry", "no-storage"]
)
def test_clearing_symmetries(dao_10_2: StudyDao, symmetries: dict[str, ReserveSymmetries]) -> None:
    dao = dao_10_2
    _set_up(dao)

    dao.save_st_storage_reserve_certifications(
        {"fr": {R1: {"sts1": StorageReserveCertification()}, R2: {"sts1": StorageReserveCertification()}}}
    )
    dao.save_st_storage_reserve_symmetries({"fr": {"sts1": [[R1, R2]]}})

    # Ensures it's not empty
    assert dao.get_st_storage_reserve_symmetries("fr") != {}

    # Whatever the way it is expressed, clearing the symmetries references no reserve,
    # so it must not require any certification.
    dao.save_st_storage_reserve_symmetries({"fr": symmetries})

    # Ensures it's now empty
    assert dao.get_st_storage_reserve_symmetries("fr") == {}


def test_symmetries_removal_when_deleting_st_storage_or_certification(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    _set_up(dao)

    # Both st-storages are certified on both reserves and symmetric on the r1/r2 pair.
    dao.save_st_storage_reserve_certifications(
        {
            "fr": {
                R1: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
                R2: {"sts1": StorageReserveCertification(), "sts2": StorageReserveCertification()},
            }
        }
    )
    dao.save_st_storage_reserve_symmetries({"fr": {"sts1": [[R1, R2]], "sts2": [[R1, R2]]}})

    # Removes the short-term storage `sts1`.
    dao.delete_st_storage("fr", STStorage(id="sts1", name="sts1"))

    # The certifications of the deleted st-storage are gone, sts2 is untouched.
    assert dao.get_st_storage_reserve_certifications("fr") == {
        R1: {"sts2": StorageReserveCertification()},
        R2: {"sts2": StorageReserveCertification()},
    }

    # Same for the symmetries.
    assert dao.get_st_storage_reserve_symmetries("fr") == {"sts2": [[R1, R2]]}

    # Removing a certification should also clean the symmetries.
    dao.save_st_storage_reserve_certifications({"fr": {}})

    assert dao.get_st_storage_reserve_symmetries("fr") == {}


def test_saving_certifications_raises_on_unknown_area(dao_10_2: StudyDao) -> None:
    # Clearing produces no row to insert, so the area must be checked before the rows are built.
    dao = dao_10_2
    _set_up(dao)

    with pytest.raises(AreaNotFound):
        dao.save_st_storage_reserve_certifications({"unknown": {}})

    with pytest.raises(AreaNotFound):
        # The valid area produces rows, the invalid one only a `DELETE`: the check must still catch it.
        dao.save_st_storage_reserve_certifications({"fr": {R1: {"sts1": StorageReserveCertification()}}, "unknown": {}})


def test_saving_symmetries_raises_on_unknown_area(dao_10_2: StudyDao) -> None:
    # Clearing produces no row to insert, so the area must be checked before the rows are built.
    dao = dao_10_2
    _set_up(dao)
    dao.save_st_storage_reserve_certifications(
        {"fr": {R1: {"sts1": StorageReserveCertification()}, R2: {"sts1": StorageReserveCertification()}}}
    )

    with pytest.raises(AreaNotFound):
        dao.save_st_storage_reserve_symmetries({"unknown": {}})

    with pytest.raises(AreaNotFound):
        dao.save_st_storage_reserve_symmetries({"fr": {"sts1": [[R1, R2]]}, "unknown": {}})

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

from antarest.core.exceptions import AreaNotFound, ReserveCertificationsNotFound
from antarest.study.business.model.area_properties_model import AreaProperties
from antarest.study.business.model.reserve_certification_model import ThermalReserveCertification
from antarest.study.business.model.reserve_definition_model import ReserveDefinition, ReserveDefinitionId, ReserveType
from antarest.study.business.model.thermal_cluster_model import ThermalCluster, initialize_thermal_cluster
from antarest.study.dao.api.study_dao import StudyDao

R1 = ReserveDefinitionId("r1")
R2 = ReserveDefinitionId("r2")
R3 = ReserveDefinitionId("r3")
R4 = ReserveDefinitionId("r4")


def _set_up(dao: StudyDao) -> None:
    # Create 1 area with 2 thermal clusters and 4 reserves
    dao.save_areas_with_properties({"fr": AreaProperties()})
    th1 = ThermalCluster(id="th1", name="th1")
    th2 = ThermalCluster(id="th2", name="th2")
    initialize_thermal_cluster(th1, dao.get_version())
    initialize_thermal_cluster(th2, dao.get_version())
    dao.save_thermals({"fr": [th1, th2]})
    reserves = []
    for reserve_name in [R1, R2, R3, R4]:
        reserves.append(ReserveDefinition.model_validate({"name": reserve_name, "type": ReserveType.DOWN}))
    dao.save_reserve_definitions({"fr": reserves})


def test_symmetries_and_certifications_do_not_overwrite_each_other(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    _set_up(dao)

    # A cluster can only be symmetric on reserves it is certified for, so certify both clusters first.
    certification = ThermalReserveCertification()
    certifications = {
        R1: {"th1": certification, "th2": certification},
        R2: {"th1": certification, "th2": certification},
        R3: {"th1": certification, "th2": certification},
        R4: {"th1": certification},
    }
    dao.save_thermal_reserve_certifications({"fr": certifications})

    # Save 2 symmetries. Then rewrite the certifications. Ensures the certification writing didn't affect the
    # symmetries.
    dao.save_thermal_reserve_symmetries({"fr": {"th1": [[R1, R2], [R3, R4]]}})
    dao.save_thermal_reserve_certifications({"fr": certifications})

    assert dao.get_thermal_reserve_symmetries("fr") == {"th1": [[R1, R2], [R3, R4]]}
    assert dao.get_thermal_reserve_certifications("fr") == certifications

    # Save a new symmetry. Ensures the symmetry writing didn't affect the certifications.
    dao.save_thermal_reserve_symmetries({"fr": {"th2": [[R1, R2, R3]]}})

    assert dao.get_thermal_reserve_certifications("fr") == certifications
    # The symmetry should also be overwritten by the new value.
    assert dao.get_thermal_reserve_symmetries("fr") == {"th2": [[R1, R2, R3]]}

    # Remove a certification. Should remove the related symmetries.
    dao.save_thermal_reserve_certifications({"fr": {R3: {"th1": certification}, R4: {"th1": certification}}})
    assert dao.get_all_thermal_reserve_symmetries() == {}


def test_deleting_the_last_reserves_removes_their_symmetries(dao_10_2: StudyDao) -> None:
    # Deleting a reserve cascades on the certifications and on the symmetries referencing it.
    dao = dao_10_2
    _set_up(dao)
    certification = ThermalReserveCertification()
    dao.save_thermal_reserve_certifications({"fr": {R1: {"th1": certification}, R2: {"th1": certification}}})
    dao.save_thermal_reserve_symmetries({"fr": {"th1": [[R1, R2]]}})

    # Deleting every reserve of the area leaves it without any certification and symmetries.
    dao.delete_reserve_definitions("fr", [R1, R2])

    certifications = dao.get_all_thermal_reserve_certifications()
    assert certifications == {}

    symmetries = dao.get_thermal_reserve_symmetries("fr")
    assert symmetries == {}


def test_symmetries_removal_when_deleting_thermal_cluster_or_certification(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    _set_up(dao)

    # Both clusters are certified on both reserves and symmetric on the r1/r2 pair.
    dao.save_thermal_reserve_certifications(
        {
            "fr": {
                R1: {"th1": ThermalReserveCertification(), "th2": ThermalReserveCertification()},
                R2: {"th1": ThermalReserveCertification(), "th2": ThermalReserveCertification()},
            }
        }
    )
    dao.save_thermal_reserve_symmetries({"fr": {"th1": [[R1, R2]], "th2": [[R1, R2]]}})

    # Removes the thermal cluster `th1`.
    dao.delete_thermal("fr", "th1")

    # The certifications of the deleted cluster are gone, th2 is untouched.
    assert dao.get_thermal_reserve_certifications("fr") == {
        R1: {"th2": ThermalReserveCertification()},
        R2: {"th2": ThermalReserveCertification()},
    }

    # Same for the symmetries.
    assert dao.get_thermal_reserve_symmetries("fr") == {"th2": [[R1, R2]]}

    # Removing a certification should also clean the symmetries.
    dao.save_thermal_reserve_certifications({"fr": {}})

    assert dao.get_thermal_reserve_symmetries("fr") == {}


def test_save_symmetry_without_certification_or_without_thermal(dao_10_2: StudyDao) -> None:
    dao = dao_10_2
    _set_up(dao)

    with pytest.raises(ReserveCertificationsNotFound):
        dao.save_thermal_reserve_symmetries({"fr": {"th1": [[R1, R2]]}})

    with pytest.raises(ReserveCertificationsNotFound):
        dao.save_thermal_reserve_symmetries({"fr": {"fake_thermal": [[R1, R2]]}})


def test_saving_certifications_raises_on_unknown_area(dao_10_2: StudyDao) -> None:
    # Clearing produces no row to insert, so the area must be checked before the rows are built.
    dao = dao_10_2
    _set_up(dao)

    with pytest.raises(AreaNotFound):
        dao.save_thermal_reserve_certifications({"unknown": {}})

    with pytest.raises(AreaNotFound):
        # The valid area produces rows, the invalid one only a `DELETE`: the check must still catch it.
        dao.save_thermal_reserve_certifications({"fr": {R1: {"th1": ThermalReserveCertification()}}, "unknown": {}})


def test_saving_symmetries_raises_on_unknown_area(dao_10_2: StudyDao) -> None:
    # Clearing produces no row to insert, so the area must be checked before the rows are built.
    dao = dao_10_2
    _set_up(dao)
    dao.save_thermal_reserve_certifications(
        {"fr": {R1: {"th1": ThermalReserveCertification()}, R2: {"th1": ThermalReserveCertification()}}}
    )

    with pytest.raises(AreaNotFound):
        dao.save_thermal_reserve_symmetries({"unknown": {}})

    with pytest.raises(AreaNotFound):
        dao.save_thermal_reserve_symmetries({"fr": {"th1": [[R1, R2]]}, "unknown": {}})

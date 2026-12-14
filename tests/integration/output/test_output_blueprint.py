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
from starlette.testclient import TestClient

from tests.test_helpers.dates import utc_to_local


def test_list_outputs(admin_client: TestClient, internal_study_id: str) -> None:
    client = admin_client

    res = client.get(f"/v1/studies/{internal_study_id}/outputs")

    assert res.status_code == 200

    # All the data checked here are known to be used by some of our clients,
    # in particular the "settings" section.
    # If it's to be removed in the future, we need to coordinate with them.
    assert res.json() == [
        {
            "id": "20201014-1422eco-hello",
            "name": "20201014-1422eco-hello",
            "archived": False,
            "byYear": True,
            "mode": "Economy",
            "nbYears": 1,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "2030",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Economy",
                    "nbyears": 1,
                    "simulation.end": 7,
                    "simulation.start": 1,
                    "user-playlist": True,
                    "year-by-year": True,
                },
                "optimization": {"transmission-capacities": True},
                "playlist": [1],
            },
            "synthesis": True,
        },
        {
            "id": "20201014-1425eco-goodbye",
            "name": "20201014-1425eco-goodbye",
            "archived": False,
            "byYear": True,
            "mode": "Economy",
            "nbYears": 2,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "2030",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Economy",
                    "nbyears": 2,
                    "simulation.end": 14,
                    "simulation.start": 1,
                    "user-playlist": True,
                    "year-by-year": True,
                },
                "optimization": {"transmission-capacities": True},
                "playlist": [1, 2],
            },
            "synthesis": True,
        },
        {
            "id": "20201014-1427eco",
            "name": "20201014-1427eco",
            "archived": False,
            "byYear": False,
            "mode": "Economy",
            "nbYears": 1,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "2030",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Economy",
                    "nbyears": 1,
                    "simulation.end": 7,
                    "simulation.start": 1,
                    "user-playlist": True,
                    "year-by-year": False,
                },
                "optimization": {"transmission-capacities": True},
                "playlist": [1],
            },
            "synthesis": True,
        },
        {
            "id": "20201014-1430adq",
            "name": "20201014-1430adq",
            "archived": False,
            "byYear": False,
            "mode": "Adequacy",
            "nbYears": 1,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "2030",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Adequacy",
                    "nbyears": 1,
                    "simulation.end": 7,
                    "simulation.start": 1,
                    "user-playlist": True,
                    "year-by-year": False,
                },
                "optimization": {"transmission-capacities": True},
                "playlist": [1],
            },
            "synthesis": True,
        },
        {
            "id": "20201014-1430adq-2",
            "name": "20201014-1430adq-2",
            "archived": True,
            "byYear": False,
            "mode": "Adequacy",
            "nbYears": 1,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "2030",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Adequacy",
                    "nbyears": 1,
                    "simulation.end": 7,
                    "simulation.start": 1,
                    "user-playlist": True,
                    "year-by-year": False,
                },
                "optimization": {"transmission-capacities": True},
                "playlist": [1],
            },
            "synthesis": True,
        },
        {
            "id": "20241807-1540eco-extra-outputs",
            "name": "20241807-1540eco-extra-outputs",
            "archived": False,
            "byYear": True,
            "mode": "Economy",
            "nbYears": 1,
            "storageType": "IN_STUDY_FILE_TREE",
            "outputType": "LEGACY",
            "settings": {
                "general": {
                    "first-month-in-year": "january",
                    "first.weekday": "Monday",
                    "horizon": "",
                    "january.1st": "Monday",
                    "leapyear": False,
                    "mode": "Economy",
                    "nbyears": 1,
                    "simulation.end": 365,
                    "simulation.start": 1,
                    "user-playlist": False,
                    "year-by-year": True,
                },
                "optimization": {"transmission-capacities": "local-values"},
                "playlist": [],
            },
            "synthesis": True,
        },
    ]


def test_convert_output(admin_client: TestClient, internal_study_id: str) -> None:
    client = admin_client
    url = f"/v1/studies/{internal_study_id}/output/{{}}/_convert?storage_type=OUT_OF_STUDY_FILE_TREE"
    # The conversion rebuilds the output name from its timestamp, in the local time zone
    converted_id = f"{utc_to_local('20201014-1227')}eco"

    res = client.post(url.format("20201014-1427eco"))
    assert res.status_code == 200, res.json()

    outputs = client.get(f"/v1/studies/{internal_study_id}/outputs").json()
    assert next(o["storageType"] for o in outputs if o["id"] == converted_id) == "OUT_OF_STUDY_FILE_TREE"

    # The output is already in the target storage
    res = client.post(url.format(converted_id))
    assert res.status_code == 400, res.json()

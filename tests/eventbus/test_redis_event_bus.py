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

from unittest.mock import Mock

from antarest.core.interfaces.eventbus import Event, EventType
from antarest.core.model import PermissionInfo, PublicMode
from antarest.eventbus.business.redis_eventbus import RedisEventBus


def test_lifecycle() -> None:
    redis_client = Mock()
    pubsub_mock = Mock()
    redis_client.pubsub.return_value = pubsub_mock
    eventbus = RedisEventBus(redis_client)
    pubsub_mock.subscribe.assert_called_once_with("events")

    event = Event(
        type=EventType.STUDY_EDITED,
        payload="foo",
        permissions=PermissionInfo(public_mode=PublicMode.READ),
    )

    serialized = event.model_dump_json()
    pubsub_mock.get_message = Mock(side_effect=[{"data": serialized}, {"data": serialized}, None])
    eventbus.push_event(event)
    redis_client.publish.assert_called_once_with("events", serialized)
    assert eventbus.get_events() == [event, event]

    eventbus.close()
    pubsub_mock.unsubscribe.assert_called_once()
    pubsub_mock.close.assert_called_once()
    redis_client.close.assert_called_once()


def test_close_tolerates_errors() -> None:
    redis_client = Mock()
    pubsub_mock = Mock()
    pubsub_mock.unsubscribe.side_effect = RuntimeError("already closed")
    pubsub_mock.close.side_effect = RuntimeError("close failed")
    redis_client.pubsub.return_value = pubsub_mock

    eventbus = RedisEventBus(redis_client)
    eventbus.close()

    pubsub_mock.unsubscribe.assert_called_once()
    pubsub_mock.close.assert_called_once()
    redis_client.close.assert_called_once()

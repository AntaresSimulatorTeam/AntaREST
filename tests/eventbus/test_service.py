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

import time
from collections.abc import Awaitable, Callable
from unittest.mock import Mock, patch

from typing_extensions import override

from antarest.core.interfaces.eventbus import Event, EventType
from antarest.core.model import PermissionInfo, PublicMode
from antarest.eventbus.business.local_eventbus import LocalEventBus
from antarest.eventbus.main import build_eventbus
from antarest.eventbus.service import EVENT_LOOP_REST_TIME, EventBusService
from tests.helpers import auto_retry_assert


def test_service_factory() -> None:
    redis_client = Mock()
    event_bus = build_eventbus(autostart=False)
    assert event_bus.backend.__class__.__name__ == "LocalEventBus"

    event_bus = build_eventbus(autostart=False, redis_client=redis_client)
    assert event_bus.backend.__class__.__name__ == "RedisEventBus"


def test_lifecycle() -> None:
    event_bus = build_eventbus(autostart=True)
    try:
        test_bucket: list[Event] = []

        def append_to_bucket(
            bucket: list[Event],
        ) -> Callable[[Event], Awaitable[None]]:
            async def _append_to_bucket(event: Event) -> None:
                bucket.append(event)

            return _append_to_bucket

        lid1 = event_bus.add_listener(append_to_bucket(test_bucket))
        lid2 = event_bus.add_listener(append_to_bucket(test_bucket), [EventType.STUDY_CREATED])
        event_bus.push(
            Event(
                type=EventType.STUDY_JOB_STARTED,
                payload="foo",
                permissions=PermissionInfo(public_mode=PublicMode.READ),
            )
        )
        event_bus.push(
            Event(
                type=EventType.STUDY_CREATED,
                payload="foo",
                permissions=PermissionInfo(public_mode=PublicMode.READ),
            )
        )
        auto_retry_assert(lambda: len(test_bucket) == 3, timeout=2)

        event_bus.remove_listener(lid1)
        event_bus.remove_listener(lid2)
        test_bucket.clear()
        event_bus.push(
            Event(
                type=EventType.STUDY_JOB_STARTED,
                payload="foo",
                permissions=PermissionInfo(public_mode=PublicMode.READ),
            )
        )
        auto_retry_assert(lambda: len(test_bucket) == 0, timeout=2)

        queue_name = "some work job"
        event_bus.add_queue_consumer(append_to_bucket(test_bucket), queue_name)
        event_bus.add_queue_consumer(append_to_bucket(test_bucket), queue_name)
        event_bus.queue(
            Event(
                type=EventType.WORKER_TASK,
                payload="worker task",
                permissions=PermissionInfo(public_mode=PublicMode.READ),
            ),
            queue_name,
        )
        auto_retry_assert(lambda: len(test_bucket) == 1, timeout=2)
    finally:
        event_bus.stop()


def test_stop_wakes_loop_and_closes_backend() -> None:
    class TrackingBackend(LocalEventBus):
        def __init__(self) -> None:
            super().__init__()
            self.close_count = 0

        @override
        def close(self) -> None:
            self.close_count += 1

    backend = TrackingBackend()
    event_bus = EventBusService(backend, autostart=True)
    thread = event_bus._thread
    assert thread is not None
    auto_retry_assert(lambda: event_bus._async_stop is not None, timeout=2)

    start = time.monotonic()
    event_bus.stop()
    elapsed = time.monotonic() - start

    assert not thread.is_alive()
    assert elapsed < EVENT_LOOP_REST_TIME / 2
    assert backend.close_count == 1

    # Calling stop a second time is safe and idempotent.
    event_bus.stop()
    assert backend.close_count == 2


def test_stop_without_start_closes_backend() -> None:
    backend = Mock(spec=LocalEventBus)
    event_bus = EventBusService(backend, autostart=False)
    event_bus.stop()
    backend.close.assert_called_once()


def test_start_in_current_thread() -> None:
    """
    `start(threaded=False)` runs the event loop in the calling thread.
    On Python 3.14 it used to crash because `asyncio.get_event_loop()`
    no longer creates a loop implicitly.
    """
    event_bus = build_eventbus(autostart=False)
    test_bucket: list[Event] = []

    async def append_to_bucket(event: Event) -> None:
        test_bucket.append(event)

    event_bus.add_listener(append_to_bucket)
    event_bus.push(
        Event(
            type=EventType.STUDY_CREATED,
            payload="foo",
            permissions=PermissionInfo(public_mode=PublicMode.READ),
        )
    )

    # The real loop never ends: process the pending events only once.
    async def process_events_once() -> None:
        await event_bus._on_events()

    with patch.object(event_bus, "_run_loop", process_events_once):
        event_bus.start(threaded=False)

    assert len(test_bucket) == 1

"""Shared fixtures."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from aiodreamscreen import DreamScreenDevice, DreamScreenTransport

from .fake_device import FakeDreamScreen, start_fake

if TYPE_CHECKING:
    from collections.abc import AsyncIterator


@pytest.fixture
async def fake() -> AsyncIterator[FakeDreamScreen]:
    device = await start_fake()
    yield device
    assert device.transport is not None
    device.transport.close()


@pytest.fixture
async def transport(fake: FakeDreamScreen) -> AsyncIterator[DreamScreenTransport]:
    transport = await DreamScreenTransport.create(
        local_host="127.0.0.1", local_port=0, device_port=fake.port
    )
    yield transport
    transport.close()
    await transport.wait_closed()


@pytest.fixture
def device(transport: DreamScreenTransport) -> DreamScreenDevice:
    return DreamScreenDevice(
        "127.0.0.1", transport, timeout=0.2, retries=1, write_interval=0
    )

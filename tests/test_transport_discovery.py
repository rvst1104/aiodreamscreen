"""Transport and discovery tests."""

from __future__ import annotations

import asyncio
import socket
from unittest.mock import patch

import pytest

from aiodreamscreen import (
    Command,
    DreamScreenConnectionError,
    DreamScreenTransport,
    Packet,
    async_discover,
)

from .fake_device import FLAGS_STATE_RESPONSE, FakeDreamScreen


@pytest.mark.usefixtures("fake")
async def test_discover(transport: DreamScreenTransport) -> None:
    found = await async_discover(
        transport, broadcast_addresses=["127.0.0.1"], timeout=0.1
    )
    assert len(found) == 1
    assert found[0].host == "127.0.0.1"
    assert found[0].state.name == "Living Room"


async def test_discover_ignores_garbage(
    transport: DreamScreenTransport, fake: FakeDreamScreen
) -> None:
    fake.payload = b"\x00" * 5
    found = await async_discover(
        transport, broadcast_addresses=["127.0.0.1"], timeout=0.1
    )
    assert found == []


async def test_discover_send_error(transport: DreamScreenTransport) -> None:
    with patch.object(transport, "send", side_effect=OSError("unreachable")):
        found = await async_discover(transport, broadcast_addresses=["10.0.0.255"])
    assert found == []


async def test_bind_error() -> None:
    blocker = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    blocker.bind(("127.0.0.1", 0))
    port = blocker.getsockname()[1]
    try:
        with (
            patch("socket.socket.bind", side_effect=OSError("in use")),
            pytest.raises(DreamScreenConnectionError, match="Cannot bind"),
        ):
            await DreamScreenTransport.create(local_host="127.0.0.1", local_port=port)
    finally:
        blocker.close()


async def test_listener_errors_and_garbage_are_isolated(
    transport: DreamScreenTransport, fake: FakeDreamScreen
) -> None:
    seen: list[Packet] = []

    def _broken(_packet: Packet, _host: str) -> None:
        raise RuntimeError

    remove_broken = transport.add_listener(_broken)
    remove_host = transport.add_listener(lambda p, _h: seen.append(p), "127.0.0.1")
    assert fake.transport is not None
    fake.transport.sendto(b"garbage", ("127.0.0.1", transport.local_port))
    fake.last_addr = ("127.0.0.1", transport.local_port)
    fake.push(Command.MODE, b"\x01")
    await asyncio.sleep(0.05)
    assert [p.command for p in seen] == [Command.MODE]
    remove_broken()
    remove_host()
    remove_host()  # removing twice is harmless
    transport.error_received(OSError("icmp"))


async def test_unbound_transport_properties() -> None:
    transport = DreamScreenTransport()
    assert transport.local_port == 0
    assert transport.is_closed
    transport.close()
    await transport.wait_closed()


@pytest.mark.usefixtures("fake")
async def test_request_from_other_host_is_ignored(
    transport: DreamScreenTransport,
) -> None:
    # Reply comes from 127.0.0.1 but we expect it from 127.0.0.2.
    with pytest.raises(DreamScreenConnectionError):
        await transport.request(
            b"\xfc\x05\xff\x30\x01\x0a\x2a",
            "127.0.0.1",
            lambda p: p.command == Command.CURRENT_STATE,
            timeout=0.1,
            reply_host="127.0.0.2",
        )
    assert FLAGS_STATE_RESPONSE == 0x60

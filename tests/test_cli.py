"""Command line tool tests."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from aiodreamscreen import DiscoveredDevice, DreamScreenTransport, async_discover, cli
from aiodreamscreen.const import Command

if TYPE_CHECKING:
    from .fake_device import FakeDreamScreen


def _args(fake: FakeDreamScreen, *rest: str) -> list[str]:
    return ["--port", str(fake.port), "--timeout", "0.2", *rest]


@pytest.fixture(autouse=True)
def _localhost_socket() -> object:
    original = DreamScreenTransport.create

    async def _create(**kwargs: int) -> DreamScreenTransport:
        return await original(
            local_host="127.0.0.1", local_port=0, device_port=kwargs["device_port"]
        )

    with patch.object(DreamScreenTransport, "create", side_effect=_create):
        yield


async def test_state(fake: FakeDreamScreen, capsys: pytest.CaptureFixture[str]) -> None:
    args = cli._parser().parse_args(_args(fake, "state", "127.0.0.1"))
    assert await cli._run(args) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "Living Room"


async def test_serial(
    fake: FakeDreamScreen, capsys: pytest.CaptureFixture[str]
) -> None:
    args = cli._parser().parse_args(_args(fake, "serial", "127.0.0.1"))
    assert await cli._run(args) == 0
    assert capsys.readouterr().out.strip() == "0A1B2C3D"
    fake.answer_serial = False
    assert await cli._run(args) == 0
    assert capsys.readouterr().out.strip() == "no answer"


async def test_listen(
    fake: FakeDreamScreen, capsys: pytest.CaptureFixture[str]
) -> None:
    args = cli._parser().parse_args(
        _args(fake, "listen", "127.0.0.1", "--seconds", "0.2")
    )
    task = asyncio.create_task(cli._run(args))
    await asyncio.sleep(0.1)
    fake.push(Command.MODE, b"\x02")
    assert await task == 0
    assert "command=0x0301" in capsys.readouterr().out


async def test_error(fake: FakeDreamScreen, capsys: pytest.CaptureFixture[str]) -> None:
    fake.answer_state = False
    args = cli._parser().parse_args(_args(fake, "state", "127.0.0.1"))
    assert await cli._run(args) == 1
    assert "Error" in capsys.readouterr().err


async def test_discover(
    fake: FakeDreamScreen, capsys: pytest.CaptureFixture[str]
) -> None:
    args = cli._parser().parse_args(_args(fake, "discover"))
    with patch.object(cli, "async_discover", side_effect=_discover_local):
        assert await cli._run(args) == 0
    assert "Living Room" in capsys.readouterr().out
    fake.answer_state = False
    with patch.object(cli, "async_discover", side_effect=_discover_local):
        assert await cli._run(args) == 1


async def _discover_local(
    transport: DreamScreenTransport, timeout: float
) -> list[DiscoveredDevice]:
    return await async_discover(
        transport, broadcast_addresses=["127.0.0.1"], timeout=timeout
    )


def test_main() -> None:
    calls: list[str] = []

    async def _fake_run(args: object) -> int:
        calls.append(str(getattr(args, "command", "")))
        return 0

    with patch.object(cli, "_run", new=_fake_run):
        assert cli.main(["discover"]) == 0
    assert calls == ["discover"]

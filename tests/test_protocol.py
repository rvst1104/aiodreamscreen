"""Packet framing tests, including the examples from the protocol document."""

from __future__ import annotations

import pytest

from aiodreamscreen import (
    Command,
    DreamScreenProtocolError,
    build_packet,
    crc8,
    parse_packet,
)
from aiodreamscreen.device import READ_STATE_PACKET


def test_set_mode_example_from_protocol_doc() -> None:
    packet = build_packet(Command.MODE, b"\x00", group=1, flags=0x21)
    assert packet == bytes.fromhex("FC0601210301 00C6".replace(" ", ""))


def test_read_state_example_from_protocol_doc() -> None:
    assert bytes.fromhex("FC05FF30010A2A") == READ_STATE_PACKET


def test_crc8_of_empty_input() -> None:
    assert crc8(b"") == 0


def test_roundtrip() -> None:
    raw = build_packet(Command.AMBIENT_COLOR, b"\x01\x02\x03", group=4, flags=0x11)
    packet = parse_packet(raw)
    assert packet.group == 4
    assert packet.flags == 0x11
    assert packet.command == Command.AMBIENT_COLOR
    assert packet.payload == b"\x01\x02\x03"
    assert packet.is_write
    assert packet.is_response_requested
    assert not packet.is_response
    assert not packet.is_group_broadcast


@pytest.mark.parametrize(
    ("data", "reason"),
    [
        (b"\xfc\x05", "too short"),
        (bytes.fromhex("FD05FF30010A2A"), "start byte"),
        (bytes.fromhex("FC06FF30010A2A"), "Length"),
        (bytes.fromhex("FC05FF30010A2B"), "CRC"),
    ],
)
def test_parse_rejects_invalid(data: bytes, reason: str) -> None:
    with pytest.raises(DreamScreenProtocolError, match=reason):
        parse_packet(data)


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"command": Command.NAME, "payload": bytes(251)}, "too long"),
        ({"command": 0x10000}, "Invalid command"),
        ({"command": Command.MODE, "group": 256}, "one byte"),
        ({"command": Command.MODE, "flags": -1}, "one byte"),
    ],
)
def test_build_rejects_invalid(kwargs: dict[str, int | bytes], match: str) -> None:
    with pytest.raises(ValueError, match=match):
        build_packet(**kwargs)  # type: ignore[arg-type]

"""Packet framing for the DreamScreen V2 WiFi UDP protocol.

A packet looks like this::

    0xFC | length | group | flags | cmd upper | cmd lower | payload ... | crc8

``length`` counts from the group byte up to and including the CRC.
The CRC is a CRC-8 (polynomial 0x07, init 0x00) over every byte before it.
"""

from __future__ import annotations

from dataclasses import dataclass

from .const import (
    FLAG_GROUP_BROADCAST,
    FLAG_RESPONSE,
    FLAG_RESPONSE_REQUESTED,
    FLAG_WRITE,
    FLAGS_WRITE_UNICAST,
    MAX_PAYLOAD_LENGTH,
    START_OF_PACKET,
)
from .exceptions import DreamScreenProtocolError

_HEADER_LENGTH = 6
_MIN_PACKET_LENGTH = _HEADER_LENGTH + 1


def _build_crc_table() -> tuple[int, ...]:
    table = []
    for byte in range(256):
        crc = byte
        for _ in range(8):
            crc = ((crc << 1) ^ 0x07) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
        table.append(crc)
    return tuple(table)


_CRC_TABLE = _build_crc_table()


def crc8(data: bytes) -> int:
    """Return the CRC-8 the DreamScreen expects for ``data``."""
    crc = 0
    for byte in data:
        crc = _CRC_TABLE[crc ^ byte]
    return crc


@dataclass(frozen=True, slots=True)
class Packet:
    """A parsed DreamScreen packet."""

    group: int
    flags: int
    command: int
    payload: bytes

    @property
    def is_response(self) -> bool:
        """Return True if the packet answers a read."""
        return bool(self.flags & FLAG_RESPONSE)

    @property
    def is_write(self) -> bool:
        """Return True if the packet writes a value."""
        return bool(self.flags & FLAG_WRITE)

    @property
    def is_group_broadcast(self) -> bool:
        """Return True if the packet addresses a whole group."""
        return bool(self.flags & FLAG_GROUP_BROADCAST)

    @property
    def is_response_requested(self) -> bool:
        """Return True if the sender asks for an answer."""
        return bool(self.flags & FLAG_RESPONSE_REQUESTED)


def build_packet(
    command: int,
    payload: bytes = b"",
    *,
    group: int = 0,
    flags: int = FLAGS_WRITE_UNICAST,
) -> bytes:
    """Build a complete packet including start byte and CRC."""
    if len(payload) > MAX_PAYLOAD_LENGTH:
        msg = f"Payload too long: {len(payload)} bytes"
        raise ValueError(msg)
    if not 0 <= command <= 0xFFFF:
        msg = f"Invalid command: {command:#x}"
        raise ValueError(msg)
    if not 0 <= group <= 0xFF or not 0 <= flags <= 0xFF:
        msg = "Group and flags must fit into one byte"
        raise ValueError(msg)
    data = (
        bytes(
            (
                START_OF_PACKET,
                len(payload) + 5,
                group,
                flags,
                command >> 8,
                command & 0xFF,
            )
        )
        + payload
    )
    return data + bytes((crc8(data),))


def parse_packet(data: bytes) -> Packet:
    """Parse and validate a packet received from the network."""
    if len(data) < _MIN_PACKET_LENGTH:
        msg = f"Packet too short: {data.hex()}"
        raise DreamScreenProtocolError(msg)
    if data[0] != START_OF_PACKET:
        msg = f"Missing start byte: {data.hex()}"
        raise DreamScreenProtocolError(msg)
    if data[1] != len(data) - 2:
        msg = f"Length byte {data[1]} does not match packet size {len(data)}"
        raise DreamScreenProtocolError(msg)
    if crc8(data[:-1]) != data[-1]:
        msg = f"CRC mismatch: {data.hex()}"
        raise DreamScreenProtocolError(msg)
    return Packet(
        group=data[2],
        flags=data[3],
        command=(data[4] << 8) | data[5],
        payload=bytes(data[_HEADER_LENGTH:-1]),
    )

"""A fake DreamScreen that answers on localhost, for tests."""

from __future__ import annotations

import asyncio

from aiodreamscreen.const import (
    FLAG_RESPONSE,
    FLAGS_WRITE_UNICAST,
    Command,
    ProductId,
)
from aiodreamscreen.protocol import Packet, build_packet, parse_packet
from aiodreamscreen.state import encode_name

FLAGS_STATE_RESPONSE = 0x60
SERIAL = bytes.fromhex("0A1B2C3D")


def make_4k_payload(  # noqa: PLR0913
    *,
    name: str = "Living Room",
    group: int = 0,
    mode: int = 1,
    brightness: int = 85,
    product_id: int = ProductId.DREAMSCREEN_4K,
    length: int = 140,
) -> bytes:
    """Return a realistic HD/4K state payload (``length`` bytes + product id)."""
    data = bytearray(140)
    data[0:16] = encode_name(name)
    data[16:32] = encode_name("Group")
    data[32] = group
    data[33] = mode
    data[34] = brightness
    data[35] = 0x0F
    data[36:40] = bytes((100, 100, 100, 100))
    data[40:43] = bytes((255, 237, 170))
    data[43:46] = bytes((255, 255, 255))
    data[46:52] = bytes((8, 16, 48, 0, 7, 0))
    data[52] = 1
    data[53:56] = bytes((2, 1, 0))
    data[56:59] = bytes((100, 100, 100))
    data[59:62] = bytes((5, 5, 5))
    data[62] = 5
    data[63] = 20
    data[69] = 1
    data[70] = 0
    data[73] = 0
    data[75:91] = encode_name("Apple TV")
    data[91:107] = encode_name("VU+")
    data[107:123] = encode_name("HDMI 3")
    data[123] = 1
    data[124] = 1
    data[125] = 1
    data[127] = 3
    data[128] = 0
    data[129] = 0b011
    data[130:132] = bytes((1, 6))
    data[132:134] = bytes((5, 6))
    data[134] = 1  # color boost low
    data[135] = 1
    data[136] = 0
    data[137] = 0
    data[138] = 0
    data[139] = 1
    return bytes(data[:length]) + bytes((product_id,))


def make_sidekick_payload() -> bytes:
    """Return a SideKick state payload (62 bytes + product id)."""
    data = bytearray(62)
    data[0:16] = encode_name("SideKick")
    data[16:32] = encode_name("Group")
    data[33] = 3
    data[34] = 50
    data[35:38] = bytes((10, 20, 30))
    data[38:41] = bytes((255, 255, 255))
    data[41] = 4
    data[57:59] = bytes((2, 1))
    data[59] = 1
    data[60] = 2
    return bytes(data) + bytes((ProductId.SIDEKICK,))


class FakeDreamScreen(asyncio.DatagramProtocol):
    """Answers state, serial and ping reads; records writes."""

    def __init__(self, payload: bytes | None = None) -> None:
        self.payload = payload if payload is not None else make_4k_payload()
        self.received: list[Packet] = []
        self.answer_state = True
        self.answer_serial = True
        self.transport: asyncio.DatagramTransport | None = None
        self.last_addr: tuple[str, int] | None = None

    @property
    def port(self) -> int:
        assert self.transport is not None
        return int(self.transport.get_extra_info("sockname")[1])

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.DatagramTransport)
        self.transport = transport

    def datagram_received(self, data: bytes, addr: tuple[str | object, ...]) -> None:
        packet = parse_packet(data)
        self.received.append(packet)
        reply_to = (str(addr[0]), int(str(addr[1])))
        self.last_addr = reply_to
        assert self.transport is not None
        if packet.command == Command.CURRENT_STATE and self.answer_state:
            self.transport.sendto(
                build_packet(
                    Command.CURRENT_STATE,
                    self.payload,
                    group=0xFF,
                    flags=FLAGS_STATE_RESPONSE,
                ),
                reply_to,
            )
        elif packet.command == Command.SERIAL_NUMBER and self.answer_serial:
            self.transport.sendto(
                build_packet(Command.SERIAL_NUMBER, SERIAL, flags=FLAG_RESPONSE),
                reply_to,
            )
        elif packet.command == Command.PING:
            self.transport.sendto(
                build_packet(Command.PING, b"\x01", flags=FLAG_RESPONSE), reply_to
            )

    def push(
        self, command: int, payload: bytes, flags: int = FLAGS_WRITE_UNICAST
    ) -> None:
        """Send an unsolicited packet to the last client."""
        assert self.transport is not None
        assert self.last_addr is not None
        self.transport.sendto(
            build_packet(command, payload, flags=flags), self.last_addr
        )

    def writes(self) -> list[tuple[int, bytes]]:
        """Return (command, payload) of all write packets received."""
        return [(p.command, p.payload) for p in self.received if p.is_write]


async def start_fake(payload: bytes | None = None) -> FakeDreamScreen:
    """Start a fake device on a random localhost port."""
    loop = asyncio.get_running_loop()
    _, protocol = await loop.create_datagram_endpoint(
        lambda: FakeDreamScreen(payload), local_addr=("127.0.0.1", 0)
    )
    return protocol

"""Shared asyncio UDP endpoint.

DreamScreen devices always answer to UDP port 8888, whatever port a request
came from. So one process needs exactly one socket bound to that port, and
every device and every discovery run shares it. Incoming packets are routed
by the sender's IP address.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import socket
from collections.abc import Callable
from dataclasses import dataclass, field

from .const import DEFAULT_PORT
from .exceptions import (
    DreamScreenConnectionError,
    DreamScreenProtocolError,
    DreamScreenTimeoutError,
)
from .protocol import Packet, parse_packet

_LOGGER = logging.getLogger(__name__)

PacketCallback = Callable[[Packet, str], None]
PacketMatcher = Callable[[Packet], bool]


@dataclass(slots=True)
class _Waiter:
    host: str | None
    matcher: PacketMatcher
    future: asyncio.Future[tuple[Packet, str]] = field(repr=False)


class DreamScreenTransport(asyncio.DatagramProtocol):
    """One UDP socket for all DreamScreen traffic of a process."""

    def __init__(self, device_port: int = DEFAULT_PORT) -> None:
        """Initialize; use :meth:`create` to get a bound instance."""
        self.device_port = device_port
        self._transport: asyncio.DatagramTransport | None = None
        self._host_listeners: dict[str, list[PacketCallback]] = {}
        self._listeners: list[PacketCallback] = []
        self._waiters: list[_Waiter] = []
        self._closed = asyncio.Event()

    @classmethod
    async def create(
        cls,
        *,
        local_host: str = "0.0.0.0",  # noqa: S104 - must hear broadcasts
        local_port: int = DEFAULT_PORT,
        device_port: int = DEFAULT_PORT,
    ) -> DreamScreenTransport:
        """Bind the socket and return a ready transport."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind((local_host, local_port))
            sock.setblocking(False)
        except OSError as err:
            sock.close()
            msg = f"Cannot bind UDP port {local_port}: {err}"
            raise DreamScreenConnectionError(msg) from err
        loop = asyncio.get_running_loop()
        _, protocol = await loop.create_datagram_endpoint(
            lambda: cls(device_port=device_port), sock=sock
        )
        return protocol

    @property
    def local_port(self) -> int:
        """Return the port the socket is bound to."""
        if self._transport is None:
            return 0
        return int(self._transport.get_extra_info("sockname")[1])

    @property
    def is_closed(self) -> bool:
        """Return True once the socket is closed."""
        return self._transport is None or self._transport.is_closing()

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        """Store the transport."""
        assert isinstance(transport, asyncio.DatagramTransport)  # noqa: S101
        self._transport = transport

    def connection_lost(self, exc: Exception | None) -> None:  # noqa: ARG002
        """Fail all pending requests."""
        for waiter in self._waiters:
            if not waiter.future.done():
                waiter.future.set_exception(
                    DreamScreenConnectionError("Transport closed")
                )
        self._waiters.clear()
        self._closed.set()

    def error_received(self, exc: Exception) -> None:
        """Log socket errors (e.g. ICMP port unreachable)."""
        _LOGGER.debug("UDP error: %s", exc)

    def datagram_received(self, data: bytes, addr: tuple[str | object, ...]) -> None:
        """Parse a datagram and hand it to waiters and listeners."""
        host = str(addr[0])
        try:
            packet = parse_packet(data)
        except DreamScreenProtocolError as err:
            _LOGGER.debug("Ignoring datagram from %s: %s", host, err)
            return
        _LOGGER.debug(
            "Received from %s: command=%#06x flags=%#04x payload=%s",
            host,
            packet.command,
            packet.flags,
            packet.payload.hex(),
        )
        for waiter in list(self._waiters):
            if waiter.future.done():
                continue
            if waiter.host is not None and waiter.host != host:
                continue
            if waiter.matcher(packet):
                waiter.future.set_result((packet, host))
        for callback in [*self._host_listeners.get(host, ()), *self._listeners]:
            try:
                callback(packet, host)
            except Exception:
                _LOGGER.exception("Error in DreamScreen packet listener")

    def send(self, data: bytes, host: str) -> None:
        """Send raw bytes to ``host``."""
        if self._transport is None or self._transport.is_closing():
            msg = "Transport is closed"
            raise DreamScreenConnectionError(msg)
        _LOGGER.debug("Sending to %s: %s", host, data.hex())
        self._transport.sendto(data, (host, self.device_port))

    async def request(
        self,
        data: bytes,
        host: str,
        matcher: PacketMatcher,
        *,
        timeout: float,
        reply_host: str | None = None,
    ) -> Packet:
        """Send ``data`` and wait for the first packet ``matcher`` accepts.

        ``reply_host`` defaults to ``host``; pass ``None`` explicitly via
        :meth:`wait_for` for replies from any address.
        """
        loop = asyncio.get_running_loop()
        waiter = _Waiter(
            host=reply_host or host, matcher=matcher, future=loop.create_future()
        )
        self._waiters.append(waiter)
        try:
            self.send(data, host)
            async with asyncio.timeout(timeout):
                packet, _ = await waiter.future
        except TimeoutError as err:
            msg = f"No answer from {host} within {timeout}s"
            raise DreamScreenTimeoutError(msg) from err
        finally:
            with contextlib.suppress(ValueError):
                self._waiters.remove(waiter)
        return packet

    def add_listener(
        self, callback: PacketCallback, host: str | None = None
    ) -> Callable[[], None]:
        """Call ``callback`` for every packet (from ``host`` only, if given)."""
        target = (
            self._listeners
            if host is None
            else self._host_listeners.setdefault(host, [])
        )
        target.append(callback)

        def _remove() -> None:
            with contextlib.suppress(ValueError):
                target.remove(callback)
            if host is not None and not self._host_listeners.get(host):
                self._host_listeners.pop(host, None)

        return _remove

    def close(self) -> None:
        """Close the socket."""
        if self._transport is not None:
            self._transport.close()

    async def wait_closed(self) -> None:
        """Wait until the socket is closed."""
        if self._transport is None:
            return
        await self._closed.wait()

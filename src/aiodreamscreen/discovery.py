"""Find DreamScreen devices with the 'read current state' broadcast."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .const import BROADCAST_ADDRESS, DEFAULT_TIMEOUT, Command
from .device import READ_STATE_PACKET
from .exceptions import DreamScreenConnectionError, DreamScreenProtocolError
from .state import DreamScreenState

if TYPE_CHECKING:
    from collections.abc import Iterable

    from .protocol import Packet
    from .transport import DreamScreenTransport

_LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class DiscoveredDevice:
    """A device that answered the discovery broadcast."""

    host: str
    state: DreamScreenState


async def async_discover(
    transport: DreamScreenTransport,
    *,
    broadcast_addresses: Iterable[str] = (BROADCAST_ADDRESS,),
    timeout: float = DEFAULT_TIMEOUT,
) -> list[DiscoveredDevice]:
    """Broadcast a state request and collect every answer for ``timeout`` s."""
    found: dict[str, DiscoveredDevice] = {}

    def _collect(packet: Packet, host: str) -> None:
        if packet.command != Command.CURRENT_STATE or not packet.is_response:
            return
        try:
            state = DreamScreenState.from_payload(packet.payload)
        except DreamScreenProtocolError as err:
            _LOGGER.debug("Ignoring bad state from %s: %s", host, err)
            return
        found[host] = DiscoveredDevice(host=host, state=state)

    remove = transport.add_listener(_collect)
    try:
        sent = False
        for address in broadcast_addresses:
            try:
                transport.send(READ_STATE_PACKET, address)
                sent = True
            except (OSError, DreamScreenConnectionError) as err:
                _LOGGER.debug("Discovery to %s failed: %s", address, err)
        if sent:
            await asyncio.sleep(timeout)
    finally:
        remove()
    return sorted(found.values(), key=lambda d: d.host)

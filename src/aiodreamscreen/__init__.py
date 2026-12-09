"""Asyncio library for DreamScreen HD, 4K, Solo and SideKick devices."""

from __future__ import annotations

from .const import (
    DEFAULT_PORT,
    AmbientModeType,
    AmbientScene,
    ColorBoost,
    Command,
    HdmiInput,
    Mode,
    MusicSource,
    MusicVisualizer,
    ProductId,
    Toggle,
)
from .device import DreamScreenDevice
from .discovery import DiscoveredDevice, async_discover
from .exceptions import (
    DreamScreenConnectionError,
    DreamScreenError,
    DreamScreenProtocolError,
    DreamScreenTimeoutError,
    DreamScreenUnsupportedError,
)
from .protocol import Packet, build_packet, crc8, parse_packet
from .state import DreamScreenState
from .transport import DreamScreenTransport

__version__ = "0.2.2"

__all__ = [
    "DEFAULT_PORT",
    "AmbientModeType",
    "AmbientScene",
    "ColorBoost",
    "Command",
    "DiscoveredDevice",
    "DreamScreenConnectionError",
    "DreamScreenDevice",
    "DreamScreenError",
    "DreamScreenProtocolError",
    "DreamScreenState",
    "DreamScreenTimeoutError",
    "DreamScreenTransport",
    "DreamScreenUnsupportedError",
    "HdmiInput",
    "Mode",
    "MusicSource",
    "MusicVisualizer",
    "Packet",
    "ProductId",
    "Toggle",
    "__version__",
    "async_discover",
    "build_packet",
    "crc8",
    "parse_packet",
]

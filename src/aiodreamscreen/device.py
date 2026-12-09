"""Async control of one DreamScreen device."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from .const import (
    DEFAULT_TIMEOUT,
    DEFAULT_WRITE_INTERVAL,
    FLAGS_DISCOVERY,
    FLAGS_READ_UNICAST,
    FLAGS_WRITE_UNICAST,
    GROUP_DISCOVERY,
    HDMI_NAME_COMMANDS,
    RESET_PIC_KEY,
    SECTOR_COUNT,
    AmbientModeType,
    AmbientScene,
    ColorBoost,
    Command,
    HdmiInput,
    Mode,
    MusicSource,
    MusicVisualizer,
    Toggle,
)
from .exceptions import (
    DreamScreenProtocolError,
    DreamScreenTimeoutError,
    DreamScreenUnsupportedError,
)
from .protocol import Packet, build_packet
from .state import DreamScreenState, Rgb, apply_write, encode_name

if TYPE_CHECKING:
    from .transport import DreamScreenTransport

_LOGGER = logging.getLogger(__name__)

StateCallback = Callable[[DreamScreenState], None]
SectorCallback = Callable[[list[Rgb]], None]

READ_STATE_PACKET = build_packet(
    Command.CURRENT_STATE, group=GROUP_DISCOVERY, flags=FLAGS_DISCOVERY
)


def _is_state_response(packet: Packet) -> bool:
    return packet.command == Command.CURRENT_STATE and packet.is_response


def _check_percent(value: int, name: str) -> None:
    if not 0 <= value <= 100:
        msg = f"{name} must be 0-100, got {value}"
        raise ValueError(msg)


def _check_rgb(rgb: Sequence[int]) -> bytes:
    if len(rgb) != 3 or any(not 0 <= c <= 255 for c in rgb):
        msg = f"Expected three values 0-255, got {rgb!r}"
        raise ValueError(msg)
    return bytes(rgb)


class DreamScreenDevice:
    """A DreamScreen HD, 4K, Solo or SideKick on the local network.

    Reads go out as unicast and wait for the answer. Writes are fire and
    forget, like in the official app; the cached state is updated right
    away and corrected by the next read. Writes go out one at a time with
    at least ``write_interval`` seconds between them, because the device
    can drop changes that arrive back to back.
    """

    def __init__(
        self,
        host: str,
        transport: DreamScreenTransport,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = 2,
        write_interval: float = DEFAULT_WRITE_INTERVAL,
    ) -> None:
        """Initialize the device; nothing is sent until the first call."""
        self.host = host
        self._write_interval = write_interval
        self._write_lock = asyncio.Lock()
        self._last_write = float("-inf")
        self._transport = transport
        self._timeout = timeout
        self._retries = retries
        self._state: DreamScreenState | None = None
        self._callbacks: list[StateCallback] = []
        self._sector_callbacks: list[SectorCallback] = []
        self._remove_listener: Callable[[], None] | None = None

    @property
    def state(self) -> DreamScreenState | None:
        """Return the last known state."""
        return self._state

    @property
    def group(self) -> int:
        """Return the group number used to address the device."""
        return self._state.group_number if self._state else 0

    # -- listening -----------------------------------------------------

    def start(self) -> None:
        """Start processing packets the device sends on its own."""
        if self._remove_listener is None:
            self._remove_listener = self._transport.add_listener(
                self._handle_packet, self.host
            )

    def stop(self) -> None:
        """Stop processing unsolicited packets."""
        if self._remove_listener is not None:
            self._remove_listener()
            self._remove_listener = None

    def register_callback(self, callback: StateCallback) -> Callable[[], None]:
        """Call ``callback`` whenever the cached state changes."""
        self._callbacks.append(callback)
        self.start()
        return lambda: self._callbacks.remove(callback)

    def subscribe_sectors(self, callback: SectorCallback) -> Callable[[], None]:
        """Receive the live colors of the 12 screen sectors.

        The device asks every 5 seconds who wants sector data; we answer as
        long as at least one callback is registered. Only HD, 4K and Solo
        stream sector data, and only to clients in their group.
        """
        self._sector_callbacks.append(callback)
        self.start()
        return lambda: self._sector_callbacks.remove(callback)

    def _set_state(self, state: DreamScreenState) -> None:
        changed = state != self._state
        self._state = state
        if changed:
            for callback in list(self._callbacks):
                callback(state)

    def _handle_packet(self, packet: Packet, _host: str) -> None:
        if _is_state_response(packet):
            try:
                self._set_state(DreamScreenState.from_payload(packet.payload))
            except DreamScreenProtocolError as err:
                _LOGGER.debug("Bad state from %s: %s", self.host, err)
        elif packet.command == Command.SUBSCRIBE_SECTORS:
            if self._sector_callbacks and not packet.is_response:
                self._transport.send(
                    build_packet(
                        Command.SUBSCRIBE_SECTORS,
                        b"\x01",
                        group=self.group,
                        flags=FLAGS_WRITE_UNICAST,
                    ),
                    self.host,
                )
        elif packet.command == Command.SECTOR_DATA:
            if len(packet.payload) >= SECTOR_COUNT * 3:
                p = packet.payload
                colors = [(p[i], p[i + 1], p[i + 2]) for i in range(0, 36, 3)]
                for sector_callback in list(self._sector_callbacks):
                    sector_callback(colors)
        elif packet.is_write and self._state is not None:
            self._set_state(apply_write(self._state, packet.command, packet.payload))

    # -- reads ---------------------------------------------------------

    async def _read(self, data: bytes, matcher: Callable[[Packet], bool]) -> Packet:
        attempts = self._retries + 1
        for attempt in range(attempts):
            try:
                return await self._transport.request(
                    data, self.host, matcher, timeout=self._timeout
                )
            except DreamScreenTimeoutError:
                if attempt == attempts - 1:
                    raise
                _LOGGER.debug("Retrying read from %s", self.host)
        raise AssertionError  # pragma: no cover

    async def async_update(self) -> DreamScreenState:
        """Read the complete current state."""
        packet = await self._read(READ_STATE_PACKET, _is_state_response)
        state = DreamScreenState.from_payload(packet.payload)
        if (
            self._state is not None
            and state.ambient_mode_type is None
            and self._state.ambient_mode_type is not None
        ):
            # HD/4K do not report the ambient mode type; keep what we know.
            state = replace(state, ambient_mode_type=self._state.ambient_mode_type)
        self._set_state(state)
        return state

    async def async_get_serial_number(self) -> str | None:
        """Read the ESP serial number, or None if the device does not answer."""
        data = build_packet(
            Command.SERIAL_NUMBER, group=self.group, flags=FLAGS_READ_UNICAST
        )
        try:
            packet = await self._read(
                data,
                lambda p: p.command == Command.SERIAL_NUMBER and p.is_response,
            )
        except DreamScreenTimeoutError:
            return None
        return packet.payload.hex().upper() or None

    async def async_ping(self) -> bool:
        """Return True if the device answers a ping."""
        data = build_packet(Command.PING, group=self.group, flags=FLAGS_READ_UNICAST)
        try:
            await self._read(data, lambda p: p.command == Command.PING)
        except DreamScreenTimeoutError:
            return False
        return True

    # -- writes --------------------------------------------------------

    async def _write(self, command: Command, payload: bytes) -> None:
        async with self._write_lock:
            wait = self._last_write + self._write_interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._transport.send(
                build_packet(
                    command, payload, group=self.group, flags=FLAGS_WRITE_UNICAST
                ),
                self.host,
            )
            self._last_write = time.monotonic()
        if self._state is not None:
            self._set_state(apply_write(self._state, command, payload))

    def _require_hdmi(self) -> None:
        if self._state is not None and not self._state.has_hdmi:
            msg = f"{self._state.product_name} has no HDMI features"
            raise DreamScreenUnsupportedError(msg)

    async def async_set_mode(self, mode: Mode) -> None:
        """Switch between sleep, video, music and ambient."""
        await self._write(Command.MODE, bytes((Mode(mode),)))

    async def async_set_brightness(self, brightness: int) -> None:
        """Set the brightness in percent (0-100)."""
        _check_percent(brightness, "Brightness")
        await self._write(Command.BRIGHTNESS, bytes((brightness,)))

    async def async_set_ambient_color(
        self, rgb: Sequence[int], *, activate: bool = True
    ) -> None:
        """Show a solid color in ambient mode."""
        payload = _check_rgb(rgb)
        await self._write(Command.AMBIENT_MODE_TYPE, bytes((AmbientModeType.COLOR,)))
        await self._write(Command.AMBIENT_COLOR, payload)
        if activate:
            await self.async_set_mode(Mode.AMBIENT)

    async def async_set_ambient_scene(
        self, scene: AmbientScene, *, activate: bool = True
    ) -> None:
        """Play a built-in scene in ambient mode."""
        await self._write(Command.AMBIENT_MODE_TYPE, bytes((AmbientModeType.SCENE,)))
        await self._write(Command.AMBIENT_SCENE, bytes((AmbientScene(scene),)))
        if activate:
            await self.async_set_mode(Mode.AMBIENT)

    async def async_set_hdmi_input(self, hdmi_input: HdmiInput) -> None:
        """Select the HDMI input (only switches if a signal is present)."""
        self._require_hdmi()
        await self._write(Command.HDMI_INPUT, bytes((HdmiInput(hdmi_input),)))

    async def async_set_hdmi_input_name(self, hdmi_input: HdmiInput, name: str) -> None:
        """Rename an HDMI input (max. 16 bytes UTF-8)."""
        self._require_hdmi()
        await self._write(HDMI_NAME_COMMANDS[HdmiInput(hdmi_input)], encode_name(name))

    async def async_set_name(self, name: str) -> None:
        """Rename the device (max. 16 bytes UTF-8)."""
        await self._write(Command.NAME, encode_name(name))

    async def async_set_music_visualizer(self, visualizer: MusicVisualizer) -> None:
        """Choose the visualizer style of music mode."""
        await self._write(
            Command.MUSIC_MODE_TYPE, bytes((MusicVisualizer(visualizer),))
        )

    async def async_set_music_source(self, source: MusicSource) -> None:
        """Choose whether music mode listens to HDMI audio or the audio jack."""
        self._require_hdmi()
        await self._write(Command.MUSIC_MODE_SOURCE, bytes((MusicSource(source),)))

    async def async_set_color_boost(self, level: ColorBoost) -> None:
        """Set the color boost level."""
        self._require_hdmi()
        await self._write(Command.COLOR_BOOST, bytes((ColorBoost(level),)))

    async def async_set_saturation(self, rgb: Sequence[int]) -> None:
        """Set the per channel color saturation (0-255 each)."""
        await self._write(Command.SATURATION, _check_rgb(rgb))

    async def async_set_minimum_luminosity(self, value: int | Sequence[int]) -> None:
        """Set the minimum luminosity, one value or one per channel."""
        values = (value, value, value) if isinstance(value, int) else value
        self._require_hdmi()
        await self._write(Command.MINIMUM_LUMINOSITY, _check_rgb(values))

    async def async_set_fade_rate(self, fade_rate: int) -> None:
        """Set how fast colors fade (0-255)."""
        if not 0 <= fade_rate <= 255:
            msg = f"Fade rate must be 0-255, got {fade_rate}"
            raise ValueError(msg)
        await self._write(Command.FADE_RATE, bytes((fade_rate,)))

    async def async_set_video_frame_delay(self, delay: int) -> None:
        """Delay the lights to match a slow TV (0-100)."""
        self._require_hdmi()
        _check_percent(delay, "Video frame delay")
        await self._write(Command.VIDEO_FRAME_DELAY, bytes((delay,)))

    async def async_set_toggle(self, toggle: Toggle, enabled: bool) -> None:  # noqa: FBT001
        """Turn an on/off setting such as HDR tone remapping on or off."""
        self._require_hdmi()
        await self._write(Command(Toggle(toggle)), b"\x01" if enabled else b"\x00")

    async def async_restart(self) -> None:
        """Restart the device (the same reset the official app uses)."""
        self._transport.send(
            build_packet(
                Command.RESET_PIC,
                RESET_PIC_KEY,
                group=self.group,
                flags=FLAGS_WRITE_UNICAST,
            ),
            self.host,
        )

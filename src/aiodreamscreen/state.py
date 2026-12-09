"""Parsing of the 'current state' payload (command 0x010A)."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from .const import (
    HDMI_NAME_COMMANDS,
    HDMI_PRODUCTS,
    NAME_LENGTH,
    PRODUCT_NAMES,
    Command,
    Mode,
    ProductId,
    Toggle,
)
from .exceptions import DreamScreenProtocolError

_MIN_PAYLOAD_LENGTH = 36  # name, group name, group number, mode, brightness, id

Rgb = tuple[int, int, int]


def decode_name(raw: bytes) -> str:
    """Decode a zero padded UTF-8 name field."""
    return raw.split(b"\x00", 1)[0].decode("utf-8", errors="replace").strip()


def encode_name(name: str) -> bytes:
    """Encode a name into the 16 byte field the device expects."""
    encoded = name.encode("utf-8")
    if len(encoded) > NAME_LENGTH:
        msg = f"Name longer than {NAME_LENGTH} bytes: {name!r}"
        raise ValueError(msg)
    return encoded.ljust(NAME_LENGTH, b"\x00")


@dataclass(frozen=True, slots=True)
class DreamScreenState:
    """Snapshot of everything a device reports about itself.

    Fields a model or firmware does not report are ``None``.
    """

    product_id: int
    name: str
    group_name: str
    group_number: int
    mode: int
    brightness: int
    ambient_color: Rgb | None = None
    saturation: Rgb | None = None
    ambient_scene: int | None = None
    ambient_mode_type: int | None = None
    fade_rate: int | None = None
    zones: int | None = None
    zones_brightness: tuple[int, ...] | None = None
    flex_setup: tuple[int, ...] | None = None
    music_mode_type: int | None = None
    music_mode_colors: Rgb | None = None
    music_mode_weights: Rgb | None = None
    minimum_luminosity: Rgb | None = None
    indicator_light_auto_off: bool | None = None
    usb_power: bool | None = None
    sector_broadcast_control: int | None = None
    sector_broadcast_timing: int | None = None
    hdmi_input: int | None = None
    music_mode_source: int | None = None
    hdmi_input_names: tuple[str, str, str] | None = None
    cec_passthrough: bool | None = None
    cec_switching: bool | None = None
    hpd: bool | None = None
    video_frame_delay: int | None = None
    letterboxing: bool | None = None
    hdmi_active_channels: int | None = None
    esp_firmware_version: tuple[int, int] | None = None
    pic_version: tuple[int, int] | None = None
    color_boost: bool | None = None
    cec_power: bool | None = None
    sku_setup: int | None = None
    boot_state: int | None = None
    pillarboxing: bool | None = None
    hdr_tone_remapping: bool | None = None
    raw: bytes = field(default=b"", repr=False, compare=False)

    @property
    def product_name(self) -> str:
        """Return a human readable model name."""
        return PRODUCT_NAMES.get(self.product_id, f"Unknown ({self.product_id})")

    @property
    def is_on(self) -> bool:
        """Return True unless the device sleeps."""
        return self.mode != Mode.SLEEP

    @property
    def has_hdmi(self) -> bool:
        """Return True for models with HDMI inputs."""
        return self.product_id in HDMI_PRODUCTS

    def hdmi_input_active(self, index: int) -> bool | None:
        """Return whether HDMI input ``index`` (0-2) carries a valid signal."""
        if self.hdmi_active_channels is None:
            return None
        return bool(self.hdmi_active_channels >> index & 1)

    @property
    def firmware_version(self) -> str | None:
        """Return the ESP firmware version as text."""
        if self.esp_firmware_version is None:
            return None
        return ".".join(str(part) for part in self.esp_firmware_version)

    @property
    def hardware_version(self) -> str | None:
        """Return the PIC version as text."""
        if self.pic_version is None:
            return None
        return ".".join(str(part) for part in self.pic_version)

    def as_dict(self) -> dict[str, Any]:
        """Return the state as a JSON friendly dict, including the raw payload."""
        result: dict[str, Any] = {}
        for name in self.__dataclass_fields__:
            value = getattr(self, name)
            if name == "raw":
                value = value.hex()
            elif isinstance(value, tuple):
                value = list(value)
            result[name] = value
        result["product_name"] = self.product_name
        return result

    @classmethod
    def from_payload(cls, payload: bytes) -> DreamScreenState:
        """Parse the payload of a current state response."""
        if len(payload) < _MIN_PAYLOAD_LENGTH:
            msg = f"State payload too short ({len(payload)} bytes)"
            raise DreamScreenProtocolError(msg)
        reader = _Reader(payload)
        product_id = payload[-1]
        base: dict[str, Any] = {
            "product_id": product_id,
            "name": decode_name(payload[0:16]),
            "group_name": decode_name(payload[16:32]),
            "group_number": payload[32],
            "mode": payload[33],
            "brightness": payload[34],
            "raw": bytes(payload),
        }
        if product_id in HDMI_PRODUCTS:
            base.update(_parse_hdmi_model(reader))
        elif product_id in (ProductId.SIDEKICK, ProductId.CONNECT):
            base.update(_parse_sidekick(reader))
        return cls(**base)


class _Reader:
    """Index access that returns None past the end (product id excluded)."""

    def __init__(self, payload: bytes) -> None:
        self._data = payload[:-1]

    def byte(self, index: int) -> int | None:
        return self._data[index] if index < len(self._data) else None

    def flag(self, index: int) -> bool | None:
        value = self.byte(index)
        return None if value is None else bool(value)

    def bytes(self, start: int, length: int) -> tuple[int, ...] | None:
        if start + length > len(self._data):
            return None
        return tuple(self._data[start : start + length])

    def rgb(self, start: int) -> Rgb | None:
        value = self.bytes(start, 3)
        return None if value is None else (value[0], value[1], value[2])

    def pair(self, start: int) -> tuple[int, int] | None:
        value = self.bytes(start, 2)
        return None if value is None else (value[0], value[1])

    def name(self, start: int) -> str | None:
        value = self.bytes(start, NAME_LENGTH)
        return None if value is None else decode_name(bytes(value))


def _parse_hdmi_model(r: _Reader) -> dict[str, Any]:
    names = (r.name(75), r.name(91), r.name(107))
    return {
        "zones": r.byte(35),
        "zones_brightness": r.bytes(36, 4),
        "ambient_color": r.rgb(40),
        "saturation": r.rgb(43),
        "flex_setup": r.bytes(46, 6),
        "music_mode_type": r.byte(52),
        "music_mode_colors": r.rgb(53),
        "music_mode_weights": r.rgb(56),
        "minimum_luminosity": r.rgb(59),
        "ambient_scene": r.byte(62),
        "fade_rate": r.byte(63),
        "indicator_light_auto_off": r.flag(69),
        "usb_power": r.flag(70),
        "sector_broadcast_control": r.byte(71),
        "sector_broadcast_timing": r.byte(72),
        "hdmi_input": r.byte(73),
        "music_mode_source": r.byte(74),
        "hdmi_input_names": None if None in names else names,
        "cec_passthrough": r.flag(123),
        "cec_switching": r.flag(124),
        "hpd": r.flag(125),
        "video_frame_delay": r.byte(127),
        "letterboxing": r.flag(128),
        "hdmi_active_channels": r.byte(129),
        "esp_firmware_version": r.pair(130),
        "pic_version": r.pair(132),
        "color_boost": r.flag(134),
        "cec_power": r.flag(135),
        "sku_setup": r.byte(136),
        "boot_state": r.byte(137),
        "pillarboxing": r.flag(138),
        "hdr_tone_remapping": r.flag(139),
    }


def _parse_sidekick(r: _Reader) -> dict[str, Any]:
    # Layout as verified on real hardware by the Jabelius/ha-dreamscreen fork.
    return {
        "ambient_color": r.rgb(35),
        "saturation": r.rgb(38),
        "fade_rate": r.byte(41),
        "esp_firmware_version": r.pair(57),
        "ambient_mode_type": r.byte(59),
        "ambient_scene": r.byte(60),
    }


_TOGGLE_FIELDS: dict[int, str] = {
    Toggle.INDICATOR_LIGHT_AUTO_OFF: "indicator_light_auto_off",
    Toggle.USB_POWER: "usb_power",
    Toggle.CEC_PASSTHROUGH: "cec_passthrough",
    Toggle.CEC_SWITCHING: "cec_switching",
    Toggle.HPD: "hpd",
    Toggle.LETTERBOXING: "letterboxing",
    Toggle.COLOR_BOOST: "color_boost",
    Toggle.CEC_POWER: "cec_power",
    Toggle.PILLARBOXING: "pillarboxing",
    Toggle.HDR_TONE_REMAPPING: "hdr_tone_remapping",
}

_BYTE_FIELDS: dict[int, str] = {
    Command.MODE: "mode",
    Command.BRIGHTNESS: "brightness",
    Command.AMBIENT_MODE_TYPE: "ambient_mode_type",
    Command.AMBIENT_SCENE: "ambient_scene",
    Command.MUSIC_MODE_TYPE: "music_mode_type",
    Command.MUSIC_MODE_SOURCE: "music_mode_source",
    Command.FADE_RATE: "fade_rate",
    Command.HDMI_INPUT: "hdmi_input",
    Command.VIDEO_FRAME_DELAY: "video_frame_delay",
    Command.GROUP_NUMBER: "group_number",
    Command.SECTOR_BROADCAST_CONTROL: "sector_broadcast_control",
    Command.SECTOR_BROADCAST_TIMING: "sector_broadcast_timing",
    Command.HDMI_ACTIVE_CHANNELS: "hdmi_active_channels",
}

_RGB_FIELDS: dict[int, str] = {
    Command.AMBIENT_COLOR: "ambient_color",
    Command.SATURATION: "saturation",
    Command.MINIMUM_LUMINOSITY: "minimum_luminosity",
    Command.MUSIC_MODE_COLORS: "music_mode_colors",
    Command.MUSIC_MODE_WEIGHTS: "music_mode_weights",
}


def apply_write(
    state: DreamScreenState, command: int, payload: bytes
) -> DreamScreenState:
    """Return ``state`` with the effect of a write command applied.

    Used for optimistic updates after our own writes and for write packets
    the device or another app sends to the network. Unknown commands and
    malformed payloads leave the state unchanged.
    """
    if not payload:
        return state
    changes: dict[str, Any] = {}
    if command in _TOGGLE_FIELDS:
        changes[_TOGGLE_FIELDS[command]] = bool(payload[0])
    elif command in _BYTE_FIELDS:
        changes[_BYTE_FIELDS[command]] = payload[0]
    elif command in _RGB_FIELDS and len(payload) >= 3:
        changes[_RGB_FIELDS[command]] = (payload[0], payload[1], payload[2])
    if changes:
        return replace(state, **changes)
    if command == Command.NAME:
        return replace(state, name=decode_name(payload))
    if command == Command.GROUP_NAME:
        return replace(state, group_name=decode_name(payload))
    if command in HDMI_NAME_COMMANDS and state.hdmi_input_names is not None:
        names = list(state.hdmi_input_names)
        names[HDMI_NAME_COMMANDS.index(Command(command))] = decode_name(payload)
        return replace(state, hdmi_input_names=(names[0], names[1], names[2]))
    return state


__all__ = [
    "DreamScreenState",
    "apply_write",
    "decode_name",
    "encode_name",
]

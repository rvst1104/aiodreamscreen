"""State payload parsing tests."""

from __future__ import annotations

import pytest

from aiodreamscreen import Command, DreamScreenProtocolError, DreamScreenState, Toggle
from aiodreamscreen.const import ProductId
from aiodreamscreen.state import apply_write, decode_name, encode_name

from .fake_device import make_4k_payload, make_sidekick_payload


def test_parse_4k() -> None:
    state = DreamScreenState.from_payload(make_4k_payload())
    assert state.product_id == ProductId.DREAMSCREEN_4K
    assert state.product_name == "DreamScreen 4K"
    assert state.name == "Living Room"
    assert state.group_name == "Group"
    assert state.is_on
    assert state.has_hdmi
    assert state.brightness == 85
    assert state.ambient_color == (255, 237, 170)
    assert state.saturation == (255, 255, 255)
    assert state.ambient_scene == 5
    assert state.ambient_mode_type is None
    assert state.fade_rate == 20
    assert state.minimum_luminosity == (5, 5, 5)
    assert state.music_visualizer == 1
    assert state.color_boost == 1
    assert state.hdmi_input == 0
    assert state.hdmi_input_names == ("Apple TV", "VU+", "HDMI 3")
    assert state.hdmi_input_active(0) is True
    assert state.hdmi_input_active(1) is True
    assert state.hdmi_input_active(2) is False
    assert state.indicator_light_auto_off is True
    assert state.usb_power is False
    assert state.cec_power is True
    assert state.hdr_tone_remapping is True
    assert state.video_frame_delay == 3
    assert state.firmware_version == "1.6"
    assert state.hardware_version == "5.6"
    assert len(state.raw) == 141


def test_parse_old_firmware_without_optional_fields() -> None:
    state = DreamScreenState.from_payload(make_4k_payload(length=135))
    assert state.color_boost == 1
    assert state.cec_power is None
    assert state.hdr_tone_remapping is None


def test_parse_truncated_hdmi_names() -> None:
    state = DreamScreenState.from_payload(make_4k_payload(length=100))
    assert state.hdmi_input_names is None
    assert state.hdmi_input_active(0) is None
    assert state.firmware_version is None
    assert state.hardware_version is None


def test_parse_sidekick() -> None:
    state = DreamScreenState.from_payload(make_sidekick_payload())
    assert state.product_name == "SideKick"
    assert not state.has_hdmi
    assert state.ambient_color == (10, 20, 30)
    assert state.ambient_mode_type == 1
    assert state.ambient_scene == 2
    assert state.firmware_version == "2.1"
    assert state.hdmi_input is None


def test_parse_unknown_product() -> None:
    state = DreamScreenState.from_payload(make_4k_payload(product_id=0x42))
    assert state.product_name == "Unknown (66)"
    assert state.hdmi_input is None


def test_parse_too_short() -> None:
    with pytest.raises(DreamScreenProtocolError):
        DreamScreenState.from_payload(b"\x00" * 10)


def test_sleep_is_off() -> None:
    assert not DreamScreenState.from_payload(make_4k_payload(mode=0)).is_on


def test_as_dict() -> None:
    result = DreamScreenState.from_payload(make_4k_payload()).as_dict()
    assert result["hdmi_input_names"] == ["Apple TV", "VU+", "HDMI 3"]
    assert result["product_name"] == "DreamScreen 4K"
    assert isinstance(result["raw"], str)


def test_names() -> None:
    assert decode_name(b"Hi\x00garbage") == "Hi"
    assert encode_name("Hi") == b"Hi" + bytes(14)
    with pytest.raises(ValueError, match="longer"):
        encode_name("x" * 17)


@pytest.mark.parametrize(
    ("command", "payload", "attribute", "expected"),
    [
        (Command.MODE, b"\x03", "mode", 3),
        (Command.BRIGHTNESS, b"\x10", "brightness", 16),
        (Toggle.USB_POWER, b"\x01", "usb_power", True),
        (Command.AMBIENT_COLOR, b"\x01\x02\x03", "ambient_color", (1, 2, 3)),
        (Command.NAME, encode_name("TV"), "name", "TV"),
        (Command.GROUP_NAME, encode_name("G2"), "group_name", "G2"),
        (
            Command.HDMI_INPUT_NAME_2,
            encode_name("PS5"),
            "hdmi_input_names",
            ("Apple TV", "PS5", "HDMI 3"),
        ),
    ],
)
def test_apply_write(
    command: int, payload: bytes, attribute: str, expected: object
) -> None:
    state = DreamScreenState.from_payload(make_4k_payload())
    assert getattr(apply_write(state, command, payload), attribute) == expected


@pytest.mark.parametrize(
    ("command", "payload"),
    [
        (Command.MODE, b""),
        (Command.AMBIENT_COLOR, b"\x01"),
        (Command.RESET_PIC, b"sA"),
    ],
)
def test_apply_write_ignores(command: int, payload: bytes) -> None:
    state = DreamScreenState.from_payload(make_4k_payload())
    assert apply_write(state, command, payload) is state


# State payload captured from a real DreamScreen 4K (ESP firmware 1.6, PIC 5.7)
# on 2026-12-09. The serial number is not part of the state.
REAL_4K = bytes.fromhex(
    "447265616d53637265656e20344b0000756e61737369676e656400000000000000"
    "01550fffffffffffedaac8c8c81e34a4a40101020002012d2e3000000005060"
    "0daff000000010002000048444d4920312020202020202020202048444d4920"
    "322020202020202020202048444d49203320202020202020202020000001330"
    "000030106050702000301000102"
)


def test_parse_real_4k_capture() -> None:
    state = DreamScreenState.from_payload(REAL_4K)
    assert len(REAL_4K) == 141
    assert state.product_name == "DreamScreen 4K"
    assert state.name == "DreamScreen 4K"
    assert state.group_name == "unassigned"
    assert state.mode == 1
    assert state.brightness == 85
    assert state.ambient_color == (255, 237, 170)
    assert state.saturation == (200, 200, 200)
    assert state.ambient_scene == 5
    assert state.fade_rate == 6
    assert state.music_visualizer == 2
    assert state.music_source == 0
    assert state.indicator_light_auto_off is False
    assert state.usb_power is True
    assert state.hdmi_input == 0
    assert state.hdmi_input_names == ("HDMI 1", "HDMI 2", "HDMI 3")
    assert state.hdmi_input_active(0) is True
    assert state.hdmi_input_active(2) is False
    assert state.hpd is True
    assert state.cec_power is False
    assert state.color_boost == 2
    assert state.hdr_tone_remapping is True
    assert state.firmware_version == "1.6"
    assert state.hardware_version == "5.7"

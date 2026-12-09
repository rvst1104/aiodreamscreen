"""Device tests against the fake DreamScreen on localhost."""

from __future__ import annotations

import asyncio
import itertools

import pytest

from aiodreamscreen import (
    AmbientModeType,
    AmbientScene,
    ColorBoost,
    Command,
    DreamScreenConnectionError,
    DreamScreenDevice,
    DreamScreenState,
    DreamScreenTimeoutError,
    DreamScreenTransport,
    DreamScreenUnsupportedError,
    HdmiInput,
    Mode,
    MusicSource,
    MusicVisualizer,
    Toggle,
)
from aiodreamscreen.const import FLAG_RESPONSE, RESET_PIC_KEY
from aiodreamscreen.state import encode_name

from .fake_device import (
    FLAGS_STATE_RESPONSE,
    FakeDreamScreen,
    make_4k_payload,
    make_sidekick_payload,
)


async def _settle() -> None:
    await asyncio.sleep(0.05)


async def test_update(device: DreamScreenDevice) -> None:
    assert device.state is None
    assert device.group == 0
    state = await device.async_update()
    assert state.name == "Living Room"
    assert device.state == state


async def test_update_timeout(device: DreamScreenDevice, fake: FakeDreamScreen) -> None:
    fake.answer_state = False
    with pytest.raises(DreamScreenTimeoutError):
        await device.async_update()
    # one try plus one retry
    assert sum(p.command == Command.CURRENT_STATE for p in fake.received) == 2


async def test_serial_and_ping(
    device: DreamScreenDevice, fake: FakeDreamScreen
) -> None:
    assert await device.async_get_serial_number() == "0A1B2C3D"
    assert await device.async_ping()
    fake.answer_serial = False
    assert await device.async_get_serial_number() is None


async def test_ping_timeout(transport: DreamScreenTransport) -> None:
    lonely = DreamScreenDevice("127.0.0.2", transport, timeout=0.05, retries=0)
    assert not await lonely.async_ping()


async def test_writes(device: DreamScreenDevice, fake: FakeDreamScreen) -> None:
    await device.async_update()
    await device.async_set_mode(Mode.MUSIC)
    await device.async_set_brightness(42)
    await device.async_set_ambient_color((1, 2, 3))
    await device.async_set_ambient_scene(AmbientScene.OCEAN, activate=False)
    await device.async_set_hdmi_input(HdmiInput.INPUT_2)
    await device.async_set_hdmi_input_name(HdmiInput.INPUT_3, "PS5")
    await device.async_set_name("Kino")
    await device.async_set_music_visualizer(MusicVisualizer.VISUALIZER_3)
    await device.async_set_music_source(MusicSource.AUDIO_JACK)
    await device.async_set_color_boost(ColorBoost.HIGH)
    await device.async_set_saturation((10, 20, 30))
    await device.async_set_minimum_luminosity(7)
    await device.async_set_fade_rate(30)
    await device.async_set_video_frame_delay(4)
    await device.async_set_toggle(Toggle.HDR_TONE_REMAPPING, enabled=False)
    await device.async_restart()
    await _settle()
    assert fake.writes() == [
        (Command.MODE, b"\x02"),
        (Command.BRIGHTNESS, b"\x2a"),
        (Command.AMBIENT_MODE_TYPE, b"\x00"),
        (Command.AMBIENT_COLOR, b"\x01\x02\x03"),
        (Command.MODE, b"\x03"),
        (Command.AMBIENT_MODE_TYPE, b"\x01"),
        (Command.AMBIENT_SCENE, b"\x03"),
        (Command.HDMI_INPUT, b"\x01"),
        (Command.HDMI_INPUT_NAME_3, encode_name("PS5")),
        (Command.NAME, encode_name("Kino")),
        (Command.MUSIC_MODE_TYPE, b"\x02"),
        (Command.MUSIC_MODE_SOURCE, b"\x01"),
        (Command.COLOR_BOOST, b"\x03"),
        (Command.SATURATION, b"\x0a\x14\x1e"),
        (Command.MINIMUM_LUMINOSITY, b"\x07\x07\x07"),
        (Command.FADE_RATE, b"\x1e"),
        (Command.VIDEO_FRAME_DELAY, b"\x04"),
        (Command.HDR_TONE_REMAPPING, b"\x00"),
        (Command.RESET_PIC, RESET_PIC_KEY),
    ]
    state = device.state
    assert state is not None
    assert state.mode == Mode.AMBIENT
    assert state.brightness == 42
    assert state.ambient_mode_type == AmbientModeType.SCENE
    assert state.ambient_scene == AmbientScene.OCEAN
    assert state.hdmi_input_names == ("Apple TV", "VU+", "PS5")
    assert state.hdr_tone_remapping is False
    assert state.music_visualizer == MusicVisualizer.VISUALIZER_3
    assert state.music_source == MusicSource.AUDIO_JACK
    assert state.color_boost == ColorBoost.HIGH


async def test_writes_are_spaced(
    transport: DreamScreenTransport, fake: FakeDreamScreen
) -> None:
    device = DreamScreenDevice(
        "127.0.0.1", transport, timeout=0.2, retries=1, write_interval=0.05
    )
    await device.async_update()
    sent: list[float] = []
    original_send = transport.send

    def timed_send(data: bytes, host: str) -> None:
        sent.append(asyncio.get_running_loop().time())
        original_send(data, host)

    transport.send = timed_send  # type: ignore[method-assign]
    await asyncio.gather(
        device.async_set_brightness(85),
        device.async_set_mode(Mode.VIDEO),
    )
    await device.async_set_ambient_color((1, 2, 3))
    await _settle()
    assert len(sent) == 5
    gaps = [later - earlier for earlier, later in itertools.pairwise(sent)]
    assert min(gaps) >= 0.045
    assert [command for command, _ in fake.writes()] == [
        Command.BRIGHTNESS,
        Command.MODE,
        Command.AMBIENT_MODE_TYPE,
        Command.AMBIENT_COLOR,
        Command.MODE,
    ]


async def test_ambient_mode_type_survives_update(device: DreamScreenDevice) -> None:
    await device.async_update()
    await device.async_set_ambient_scene(AmbientScene.POP)
    state = await device.async_update()
    assert state.ambient_mode_type == AmbientModeType.SCENE


async def test_write_validation(device: DreamScreenDevice) -> None:
    with pytest.raises(ValueError, match="0-100"):
        await device.async_set_brightness(101)
    with pytest.raises(ValueError, match="0-255"):
        await device.async_set_ambient_color((1, 2))
    with pytest.raises(ValueError, match="0-255"):
        await device.async_set_fade_rate(256)
    with pytest.raises(ValueError, match="0-100"):
        await device.async_set_video_frame_delay(-1)


async def test_hdmi_features_rejected_on_sidekick(
    device: DreamScreenDevice, fake: FakeDreamScreen
) -> None:
    fake.payload = make_sidekick_payload()
    await device.async_update()
    with pytest.raises(DreamScreenUnsupportedError):
        await device.async_set_hdmi_input(HdmiInput.INPUT_1)
    with pytest.raises(DreamScreenUnsupportedError):
        await device.async_set_toggle(Toggle.USB_POWER, enabled=True)
    with pytest.raises(DreamScreenUnsupportedError):
        await device.async_set_color_boost(ColorBoost.LOW)


async def test_push_updates(device: DreamScreenDevice, fake: FakeDreamScreen) -> None:
    states: list[DreamScreenState] = []
    unsubscribe = device.register_callback(states.append)
    await device.async_update()
    assert len(states) == 1

    fake.push(Command.MODE, b"\x00")
    await _settle()
    assert states[-1].mode == Mode.SLEEP

    fake.push(
        Command.CURRENT_STATE,
        make_4k_payload(brightness=10),
        flags=FLAGS_STATE_RESPONSE,
    )
    await _settle()
    assert states[-1].brightness == 10

    # corrupt state is ignored
    fake.push(Command.CURRENT_STATE, b"\x00" * 10, flags=FLAGS_STATE_RESPONSE)
    # a response that is not a write does not change anything
    fake.push(Command.BRIGHTNESS, b"\x05", flags=FLAG_RESPONSE)
    await _settle()
    assert states[-1].brightness == 10

    unsubscribe()
    device.stop()
    count = len(states)
    fake.push(Command.MODE, b"\x00")
    await _settle()
    assert len(states) == count
    assert device.state is not None
    assert device.state.mode == Mode.VIDEO


async def test_push_as_sent_by_a_real_4k(
    device: DreamScreenDevice, fake: FakeDreamScreen
) -> None:
    """A real 4K reports changes with flags 0x41 (response + write)."""
    device.start()
    await device.async_update()
    fake.push(Command.MODE, b"\x00", flags=0x41)
    fake.push(Command.HDMI_INPUT, b"\x01", flags=0x41)
    fake.push(Command.HDMI_ACTIVE_CHANNELS, b"\x01", flags=0x41)
    await _settle()
    state = device.state
    assert state is not None
    assert state.mode == Mode.SLEEP
    assert state.hdmi_input == 1
    assert state.hdmi_input_active(1) is False


async def test_sector_stream(device: DreamScreenDevice, fake: FakeDreamScreen) -> None:
    await device.async_update()
    frames: list[list[tuple[int, int, int]]] = []
    unsubscribe = device.subscribe_sectors(frames.append)

    fake.push(Command.SUBSCRIBE_SECTORS, b"", flags=0x30)
    await _settle()
    assert (Command.SUBSCRIBE_SECTORS, b"\x01") in fake.writes()

    fake.push(Command.SECTOR_DATA, bytes(range(36)), flags=0x21)
    fake.push(Command.SECTOR_DATA, b"\x00", flags=0x21)  # too short, ignored
    await _settle()
    assert len(frames) == 1
    assert frames[0][0] == (0, 1, 2)
    assert frames[0][11] == (33, 34, 35)

    unsubscribe()
    count = len(fake.writes())
    fake.push(Command.SUBSCRIBE_SECTORS, b"", flags=0x30)
    await _settle()
    assert len(fake.writes()) == count


async def test_closed_transport(fake: FakeDreamScreen) -> None:
    transport = await DreamScreenTransport.create(
        local_host="127.0.0.1", local_port=0, device_port=fake.port
    )
    device = DreamScreenDevice("127.0.0.1", transport)
    transport.close()
    await transport.wait_closed()
    assert transport.is_closed
    with pytest.raises(DreamScreenConnectionError):
        await device.async_set_mode(Mode.VIDEO)


async def test_close_fails_pending_request(transport: DreamScreenTransport) -> None:
    lonely = DreamScreenDevice("127.0.0.2", transport, timeout=5, retries=0)
    task = asyncio.create_task(lonely.async_update())
    await _settle()
    transport.close()
    with pytest.raises(DreamScreenConnectionError):
        await task


async def test_concurrent_reads(
    fake: FakeDreamScreen, device: DreamScreenDevice
) -> None:
    fake.payload = make_4k_payload(name="Concurrent")
    results = await asyncio.gather(device.async_update(), device.async_ping())
    assert results[0].name == "Concurrent"
    assert results[1] is True

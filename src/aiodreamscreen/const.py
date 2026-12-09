"""Constants and enums for the DreamScreen V2 WiFi UDP protocol."""

from __future__ import annotations

from enum import IntEnum

DEFAULT_PORT = 8888
BROADCAST_ADDRESS = "255.255.255.255"
DEFAULT_TIMEOUT = 2.0
# Seconds between two writes. Back-to-back writes can leave a 4K reporting the
# new mode while its LEDs keep the old one (seen on firmware 1.6 / PIC 5.7).
DEFAULT_WRITE_INTERVAL = 0.3

START_OF_PACKET = 0xFC
MAX_PAYLOAD_LENGTH = 250

# Flags byte. Bit 6: response, bit 5: group broadcast,
# bit 4: response requested, bit 0: write.
FLAG_WRITE = 0x01
FLAG_RESPONSE_REQUESTED = 0x10
FLAG_GROUP_BROADCAST = 0x20
FLAG_RESPONSE = 0x40

FLAGS_WRITE_UNICAST = 0x11
FLAGS_WRITE_GROUP = 0x21
FLAGS_READ_UNICAST = 0x10
FLAGS_DISCOVERY = 0x30

GROUP_DISCOVERY = 0xFF

# Keys the official app sends with the reset commands.
RESET_PIC_KEY = b"sA"
RESET_ESP_KEY = b"er"


class ProductId(IntEnum):
    """Product id, always the last byte of a state payload."""

    DREAMSCREEN_HD = 0x01
    DREAMSCREEN_4K = 0x02
    SIDEKICK = 0x03
    CONNECT = 0x04
    DREAMSCREEN_SOLO = 0x07


PRODUCT_NAMES: dict[int, str] = {
    ProductId.DREAMSCREEN_HD: "DreamScreen HD",
    ProductId.DREAMSCREEN_4K: "DreamScreen 4K",
    ProductId.SIDEKICK: "SideKick",
    ProductId.CONNECT: "Connect",
    ProductId.DREAMSCREEN_SOLO: "DreamScreen Solo",
}

HDMI_PRODUCTS = frozenset(
    {ProductId.DREAMSCREEN_HD, ProductId.DREAMSCREEN_4K, ProductId.DREAMSCREEN_SOLO}
)


class Mode(IntEnum):
    """Operating mode."""

    SLEEP = 0
    VIDEO = 1
    MUSIC = 2
    AMBIENT = 3


class AmbientModeType(IntEnum):
    """What ambient mode shows."""

    COLOR = 0
    SCENE = 1


class AmbientScene(IntEnum):
    """Built-in ambient scenes."""

    RANDOM_COLOR = 0
    FIRESIDE = 1
    TWINKLE = 2
    OCEAN = 3
    RAINBOW = 4
    JULY_4TH = 5
    HOLIDAY = 6
    POP = 7
    ENCHANTED_FOREST = 8


class MusicVisualizer(IntEnum):
    """Visualizer style of music mode (command 0x0309).

    The protocol document calls this "music mode type" and describes it as
    the audio source; the official app and a real 4K show it is the
    visualizer style (four styles, 0-3).
    """

    VISUALIZER_1 = 0
    VISUALIZER_2 = 1
    VISUALIZER_3 = 2
    VISUALIZER_4 = 3


class MusicSource(IntEnum):
    """Audio source of music mode (command 0x0321), per the official app."""

    HDMI = 0
    AUDIO_JACK = 1


class ColorBoost(IntEnum):
    """Color boost level (command 0x032D), per the official app."""

    OFF = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3


class HdmiInput(IntEnum):
    """HDMI input of a DreamScreen HD / 4K / Solo."""

    INPUT_1 = 0
    INPUT_2 = 1
    INPUT_3 = 2


class Command(IntEnum):
    """Command namespace (upper byte) and command (lower byte)."""

    SERIAL_NUMBER = 0x0103
    ESP_FIRMWARE_VERSION = 0x0104
    RESET_ESP = 0x0105
    NAME = 0x0107
    GROUP_NAME = 0x0108
    GROUP_NUMBER = 0x0109
    CURRENT_STATE = 0x010A
    PING = 0x010B
    SUBSCRIBE_SECTORS = 0x010C
    PIC_VERSION = 0x0202
    DIAGNOSTIC = 0x0203
    MODE = 0x0301
    BRIGHTNESS = 0x0302
    ZONES = 0x0303
    ZONES_BRIGHTNESS = 0x0304
    AMBIENT_COLOR = 0x0305
    SATURATION = 0x0306
    AMBIENT_MODE_TYPE = 0x0308
    MUSIC_MODE_TYPE = 0x0309
    MUSIC_MODE_COLORS = 0x030A
    MUSIC_MODE_WEIGHTS = 0x030B
    MINIMUM_LUMINOSITY = 0x030C
    AMBIENT_SCENE = 0x030D
    FADE_RATE = 0x030E
    INDICATOR_LIGHT_AUTO_OFF = 0x0313
    USB_POWER = 0x0314
    SECTOR_DATA = 0x0316
    SECTOR_ASSIGNMENT = 0x0317
    SECTOR_BROADCAST_CONTROL = 0x0318
    SECTOR_BROADCAST_TIMING = 0x0319
    HDMI_INPUT = 0x0320
    MUSIC_MODE_SOURCE = 0x0321
    HDMI_INPUT_NAME_1 = 0x0323
    HDMI_INPUT_NAME_2 = 0x0324
    HDMI_INPUT_NAME_3 = 0x0325
    CEC_PASSTHROUGH = 0x0326
    CEC_SWITCHING = 0x0327
    HPD = 0x0328
    VIDEO_FRAME_DELAY = 0x032A
    LETTERBOXING = 0x032B
    HDMI_ACTIVE_CHANNELS = 0x032C
    COLOR_BOOST = 0x032D
    CEC_POWER = 0x032E
    PILLARBOXING = 0x032F
    SKU_SETUP = 0x0340
    FLEX_SETUP = 0x0341
    HDR_TONE_REMAPPING = 0x0360
    RESET_PIC = 0x0402


class Toggle(IntEnum):
    """On/off settings of a DreamScreen HD / 4K / Solo."""

    INDICATOR_LIGHT_AUTO_OFF = Command.INDICATOR_LIGHT_AUTO_OFF
    USB_POWER = Command.USB_POWER
    CEC_PASSTHROUGH = Command.CEC_PASSTHROUGH
    CEC_SWITCHING = Command.CEC_SWITCHING
    HPD = Command.HPD
    LETTERBOXING = Command.LETTERBOXING
    CEC_POWER = Command.CEC_POWER
    PILLARBOXING = Command.PILLARBOXING
    HDR_TONE_REMAPPING = Command.HDR_TONE_REMAPPING


HDMI_NAME_COMMANDS = (
    Command.HDMI_INPUT_NAME_1,
    Command.HDMI_INPUT_NAME_2,
    Command.HDMI_INPUT_NAME_3,
)

NAME_LENGTH = 16
SECTOR_COUNT = 12

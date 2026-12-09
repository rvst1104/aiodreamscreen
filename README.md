# aiodreamscreen

Asyncio library for **DreamScreen HD, 4K, Solo and SideKick** devices on the
local network (DreamScreen V2 WiFi UDP protocol, port 8888). No cloud, no
runtime dependencies, fully typed.

It powers the [DreamScreen integration for Home Assistant](https://github.com/rvst1104/ha-dreamscreen).

## Features

- Discovery via the official "read current state" broadcast
- Complete state parsing for HD / 4K / Solo (all ~40 fields of protocol rev. 5)
  and SideKick
- Every documented setting: mode, brightness, ambient color and scenes, HDMI
  input and names, music visualizer and audio source, saturation, minimum
  luminosity, fade rate, video frame delay, CEC, letterboxing, pillarboxing,
  color boost level, USB power, HDR tone remapping, indicator light, restart
- Verified on a real DreamScreen 4K; see [docs/verification.md](docs/verification.md)
- Push updates: write packets the device (or the official app) sends to the
  network update the cached state immediately
- Live colors of the 12 screen sectors (sector data subscription)
- A small command line tool for diagnostics

## Install

The package is not on PyPI yet. Install a release wheel or from git:

```bash
pip install "aiodreamscreen @ git+https://github.com/rvst1104/aiodreamscreen"
```

## Command line

```bash
# Run without installing (needs uv); works on Windows, macOS and Linux
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen discover
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen state 192.168.1.50
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen serial 192.168.1.50
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen listen 192.168.1.50 --seconds 60
```

The tool binds UDP port 8888, because DreamScreen devices always answer to that
port. Stop other DreamScreen software on the same machine first.

## Usage

```python
import asyncio

from aiodreamscreen import (
    AmbientScene,
    DreamScreenDevice,
    DreamScreenTransport,
    Mode,
    async_discover,
)


async def main() -> None:
    transport = await DreamScreenTransport.create()  # one per process
    try:
        for found in await async_discover(transport):
            print(found.host, found.state.product_name, found.state.name)

        device = DreamScreenDevice("192.168.1.50", transport)
        state = await device.async_update()
        print(state.mode, state.brightness, state.hdmi_input_names)

        await device.async_set_brightness(60)
        await device.async_set_ambient_scene(AmbientScene.FIRESIDE)
        await device.async_set_mode(Mode.VIDEO)
    finally:
        transport.close()


asyncio.run(main())
```

## Protocol notes

- Packet: `0xFC | length | group | flags | cmd hi | cmd lo | payload | crc8`
  (CRC-8, polynomial 0x07).
- Devices always reply to port 8888, so a process must own exactly one socket on
  that port; `DreamScreenTransport` is that socket and routes replies by IP.
- HD and 4K do not report whether ambient mode shows a color or a scene; the
  library remembers what it set last.

Sources: the official "DreamScreen V2 WiFi UDP Protocol" document (rev. 4) and
the community-extended rev. 5 in
[d8ahazard/DreamscreenDocs](https://github.com/d8ahazard/DreamscreenDocs),
[GregoryDosh/PyDreamScreen](https://github.com/GregoryDosh/PyDreamScreen) and the
SideKick fixes in [Jabelius/ha-dreamscreen](https://github.com/Jabelius/ha-dreamscreen).
No code was copied from them.

## Development

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run mypy
```

See [AGENTS.md](AGENTS.md) for conventions (also for coding agents).

## License

MIT

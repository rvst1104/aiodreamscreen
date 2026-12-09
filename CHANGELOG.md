# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.2] - 2026-12-09

### Fixed

- Writes go out one at a time with at least 0.3 s between them
  (`write_interval`). On a real 4K, a brightness write followed at once by a
  mode write left the device reporting video mode while its LEDs kept
  showing the ambient color.

## [0.2.1] - 2026-12-09

### Added

- Published on PyPI (trusted publishing from GitHub Actions).
- Test and documentation: a real 4K pushes changes with flags `0x41`.

## [0.2.0] - 2026-12-09

Verified against a real DreamScreen 4K (ESP firmware 1.6, PIC 5.7).

### Changed (breaking)

- `MusicModeType` is replaced by `MusicVisualizer` (four styles). Command
  0x0309 selects the visualizer, not the audio source as the protocol
  document claims. State field `music_mode_type` is now `music_visualizer`,
  `async_set_music_mode_type` is now `async_set_music_visualizer`.
- Color boost is a level (`ColorBoost`: off, low, medium, high), not a
  toggle. `Toggle.COLOR_BOOST` is removed, `state.color_boost` is an int, use
  `async_set_color_boost`.
- State field `music_mode_source` is now `music_source`.

### Added

- `MusicSource` and `async_set_music_source` (HDMI audio or audio jack).
- Test fixture with a state payload captured from a real 4K.

## [0.1.0] - 2026-12-09

### Added

- Packet framing with CRC-8 per the DreamScreen V2 WiFi UDP protocol.
- State parser for DreamScreen HD, 4K and Solo (protocol rev. 5) and SideKick.
- `DreamScreenTransport`, one shared UDP socket on port 8888.
- `DreamScreenDevice` with reads (state, serial number, ping), all documented
  settings, push updates and the sector color stream.
- Broadcast discovery.
- `aiodreamscreen` command line tool (`discover`, `state`, `serial`, `listen`).

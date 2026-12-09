# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-09

### Added

- Packet framing with CRC-8 per the DreamScreen V2 WiFi UDP protocol.
- State parser for DreamScreen HD, 4K and Solo (protocol rev. 5) and SideKick.
- `DreamScreenTransport`, one shared UDP socket on port 8888.
- `DreamScreenDevice` with reads (state, serial number, ping), all documented
  settings, push updates and the sector color stream.
- Broadcast discovery.
- `aiodreamscreen` command line tool (`discover`, `state`, `serial`, `listen`).

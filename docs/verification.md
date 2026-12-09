# Verification against real hardware

What the library assumes, and whether it has been confirmed on a real device.
Update this table when you test; note model, firmware and date.

| Behaviour | Source | Status |
| --- | --- | --- |
| Packet framing, CRC-8 | Protocol doc examples | Verified by unit tests against doc examples |
| State layout HD/4K (rev. 5) | Protocol doc rev. 5, decompiled app | **Verified** on a DreamScreen 4K (ESP 1.6, PIC 5.7), 2026-12-09: 141 byte payload, all documented fields plausible; capture in `tests/test_state.py` |
| State layout SideKick | Jabelius/ha-dreamscreen (real hardware) | Taken from that fork |
| Serial number read `0x0103` | Decompiled app | **Verified** on a 4K, 2026-12-09: 4 bytes, returned as 8 hex digits |
| Device pushes changes made by remote/app | Decompiled app handles such packets | **Verified** on a 4K, 2026-12-09: mode (`0x0301`), HDMI input (`0x0320`) and HDMI signal (`0x032C`) arrive immediately with flags `0x41` |
| Ambient mode type not in HD/4K state | Protocol doc, decompiled app | Documented; library tracks it locally |
| `0x0309` (byte 52) | Doc: audio source. App and 4K: **visualizer style 0-3** | **Corrected** in 0.2.0 (a real 4K reported 2) |
| `0x0321` (byte 74) | App: music source, 0 = HDMI audio, 1 = audio jack | Taken from the decompiled app |
| `0x032D` (byte 134) | Doc: on/off. App and 4K: **level 0 off, 1 low, 2 medium, 3 high** | **Corrected** in 0.2.0 (a real 4K reported 2) |
| Bytes 64-68 and 126 | Not documented; a 4K reports `00 da ff 00 00` and `33` | Unknown, not parsed |
| Fade rate range | Protocol doc says "probably 0-100" | **Unverified**, library accepts 0-255 |
| Restart via `RESET_PIC` with key `sA` | Decompiled app, PyDreamScreen | Used by the old Home Assistant integration |

## Write timing

On a 4K (firmware 1.6, PIC 5.7), a brightness write followed at once by a
mode write (ambient to video) left the device reporting video mode while the
LEDs kept the ambient color. Switching the mode again by hand fixed it. Since
0.2.2 the library spaces writes by at least 0.3 s (`write_interval`). Whether
0.3 s is always enough is **unverified**; the old Home Assistant scripts used
0.5 s between commands.

## How to check on Windows, macOS or Linux

```bash
uvx aiodreamscreen discover
uvx aiodreamscreen state <ip>
uvx aiodreamscreen serial <ip>
uvx aiodreamscreen listen <ip> --seconds 60
```

During `listen`, change the mode with the DreamScreen remote or the official
app. Lines such as `command=0x0301 flags=0x41` mean the device reports changes itself.

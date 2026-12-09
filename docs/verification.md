# Verification against real hardware

What the library assumes, and whether it has been confirmed on a real device.
Update this table when you test; note model, firmware and date.

| Behaviour | Source | Status |
| --- | --- | --- |
| Packet framing, CRC-8 | Protocol doc examples | Verified by unit tests against doc examples |
| State layout HD/4K (rev. 5) | Protocol doc rev. 5, decompiled app | Used by PyDreamScreen for years; full layout not yet checked on a 4K |
| State layout SideKick | Jabelius/ha-dreamscreen (real hardware) | Taken from that fork |
| Serial number read `0x0103` | Decompiled app | **Unverified** – run `aiodreamscreen serial <ip>` |
| Device pushes changes made by remote/app | Decompiled app handles such packets | **Unverified** – run `aiodreamscreen listen <ip>` and press the remote |
| Ambient mode type not in HD/4K state | Protocol doc, decompiled app | Documented; library tracks it locally |
| Music mode type 0 = audio jack, 1 = HDMI | Protocol doc rev. 5 | **Unverified** |
| Fade rate range | Protocol doc says "probably 0-100" | **Unverified**, library accepts 0-255 |
| Restart via `RESET_PIC` with key `sA` | Decompiled app, PyDreamScreen | Used by the old Home Assistant integration |

## How to check on Windows, macOS or Linux

```bash
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen discover
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen state <ip>
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen serial <ip>
uvx --from git+https://github.com/rvst1104/aiodreamscreen aiodreamscreen listen <ip> --seconds 60
```

During `listen`, change the mode with the DreamScreen remote or the official
app. Lines with `flags=0x11` or `0x21` mean the device reports changes itself.

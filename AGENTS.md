# AGENTS.md

Guidance for anyone changing this repository, human or coding agent
(Codex, Claude Code, Copilot, ...). Keep it short and current.

## What this is

`aiodreamscreen` is a dependency-free asyncio library for DreamScreen HD, 4K,
Solo and SideKick devices (UDP, port 8888). Its main consumer is
[rvst1104/ha-dreamscreen](https://github.com/rvst1104/ha-dreamscreen). Keep
Home Assistant specifics out of this library.

## Layout

| Path | Purpose |
| --- | --- |
| `src/aiodreamscreen/const.py` | Protocol constants, enums, command ids |
| `src/aiodreamscreen/protocol.py` | Packet framing and CRC-8 |
| `src/aiodreamscreen/state.py` | State payload parser, `apply_write` |
| `src/aiodreamscreen/transport.py` | The one shared UDP socket |
| `src/aiodreamscreen/device.py` | `DreamScreenDevice`: reads, writes, push, sectors |
| `src/aiodreamscreen/discovery.py` | Broadcast discovery |
| `src/aiodreamscreen/cli.py` | Diagnostic CLI |
| `tests/fake_device.py` | Fake device on localhost used by all tests |

## Commands

```bash
uv sync                     # create .venv with dev tools
uv run pytest               # tests + coverage (fails below 95 %)
uv run ruff check . && uv run ruff format --check .
uv run mypy                 # strict
```

All four must pass before a commit; CI runs the same.

## Rules

- Python ≥ 3.13, fully typed, `mypy --strict` clean, no runtime dependencies.
- Every protocol fact needs a source: the protocol document, the decompiled
  app, or a capture from a real device. Mark unverified behaviour in code
  comments and in `docs/verification.md`.
- Never send firmware, bootloader, factory reset or Wi-Fi commands
  (`0x04xx` except `RESET_PIC`, `0x0105`, `0x0115`). They can brick devices.
- New device features: add the command to `Command`, parse it in `state.py`,
  handle it in `apply_write`, add a setter in `device.py`, test against
  `FakeDreamScreen`.
- Public API changes go into `CHANGELOG.md` under "Unreleased".
- Small, focused pull requests; one topic per branch (`feat/...`, `fix/...`).
  Conventional commit messages (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).

## Releasing

Bump `__version__` in `src/aiodreamscreen/__init__.py`, move the changelog
entries under the new version and merge to `main`. The `Release` workflow tags
`vX.Y.Z`, builds wheel and sdist, attaches them to a GitHub release and
publishes to PyPI (trusted publishing, environment `pypi`). Then bump
`aiodreamscreen==X.Y.Z` in the integration's `manifest.json`.

## Parallel work

Several agents may work at the same time. Claim work through a GitHub issue
(assign or comment) before starting, work on your own branch, rebase on
`main` before opening a pull request, and never force-push `main`.

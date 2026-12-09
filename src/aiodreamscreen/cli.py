"""Command line tool to inspect DreamScreen devices.

Examples::

    aiodreamscreen discover
    aiodreamscreen state 192.168.1.50
    aiodreamscreen serial 192.168.1.50
    aiodreamscreen listen 192.168.1.50 --seconds 60

``listen`` prints every packet the device sends, which shows whether it
reports changes made with the remote or the app on its own.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from typing import TYPE_CHECKING

from . import __version__
from .const import DEFAULT_PORT
from .device import DreamScreenDevice
from .discovery import async_discover
from .exceptions import DreamScreenError
from .transport import DreamScreenTransport

if TYPE_CHECKING:
    from collections.abc import Sequence

    from .protocol import Packet


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aiodreamscreen", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="UDP port")
    parser.add_argument("--timeout", type=float, default=2.0, help="seconds")
    parser.add_argument("--debug", action="store_true", help="log every packet")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("discover", help="find devices with a broadcast")
    for name, text in (
        ("state", "print the full state as JSON"),
        ("serial", "print the serial number"),
    ):
        cmd = sub.add_parser(name, help=text)
        cmd.add_argument("host")
    listen = sub.add_parser("listen", help="print packets a device sends")
    listen.add_argument("host")
    listen.add_argument("--seconds", type=float, default=30.0)
    return parser


async def _run(args: argparse.Namespace) -> int:
    transport = await DreamScreenTransport.create(
        local_port=args.port, device_port=args.port
    )
    try:
        if args.command == "discover":
            devices = await async_discover(transport, timeout=args.timeout)
            for found in devices:
                print(  # noqa: T201
                    f"{found.host}\t{found.state.product_name}\t{found.state.name}"
                )
            if not devices:
                print("No devices found", file=sys.stderr)  # noqa: T201
                return 1
            return 0
        device = DreamScreenDevice(args.host, transport, timeout=args.timeout)
        state = await device.async_update()
        if args.command == "state":
            print(json.dumps(state.as_dict(), indent=2, ensure_ascii=False))  # noqa: T201
        elif args.command == "serial":
            serial = await device.async_get_serial_number()
            print(serial or "no answer")  # noqa: T201
        else:

            def _print(packet: Packet, host: str) -> None:
                print(  # noqa: T201
                    f"{host} command={packet.command:#06x} flags={packet.flags:#04x} "
                    f"payload={packet.payload.hex()}",
                    flush=True,
                )

            transport.add_listener(_print, args.host)
            print(f"Listening {args.seconds:.0f}s ...", file=sys.stderr)  # noqa: T201
            await asyncio.sleep(args.seconds)
    except DreamScreenError as err:
        print(f"Error: {err}", file=sys.stderr)  # noqa: T201
        return 1
    finally:
        transport.close()
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line tool."""
    args = _parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.debug else logging.WARNING)
    return asyncio.run(_run(args))


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())

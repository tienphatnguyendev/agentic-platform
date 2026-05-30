from __future__ import annotations

import argparse
from collections.abc import Sequence

import apps.cli.dev


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="platform")
    subcommands = parser.add_subparsers(dest="command", required=True)

    dev = subcommands.add_parser("dev", help="Manage the local development stack")
    dev_subcommands = dev.add_subparsers(dest="dev_command", required=True)
    for name in ("doctor", "up", "down", "status"):
        dev_subcommands.add_parser(name)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code)

    if args.command == "dev":
        dispatch = {
            "doctor": apps.cli.dev.dev_doctor,
            "up": apps.cli.dev.dev_up,
            "down": apps.cli.dev.dev_down,
            "status": apps.cli.dev.dev_status,
        }
        return dispatch[args.dev_command]()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

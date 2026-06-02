from __future__ import annotations

import argparse
import asyncio
from collections.abc import Sequence

import apps.cli.dashboard
import apps.cli.dev
import apps.cli.evaluation
import apps.cli.prototype


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="platform")
    subcommands = parser.add_subparsers(dest="command", required=True)

    dev = subcommands.add_parser("dev", help="Manage the local development stack")
    dev_subcommands = dev.add_subparsers(dest="dev_command", required=True)
    for name in ("doctor", "up", "down", "status"):
        dev_subcommands.add_parser(name)

    prototype = subcommands.add_parser("prototype", help="Manage local prototypes")
    prototype_subcommands = prototype.add_subparsers(dest="prototype_command", required=True)
    prototype_subcommands.add_parser("list")
    register = prototype_subcommands.add_parser("register")
    register.add_argument("name")

    eval_parser = subcommands.add_parser("eval", help="Run prototype evaluations")
    eval_parser.add_argument("prototype_name")
    eval_parser.add_argument("--actor", default="local_builder")
    eval_parser.add_argument("--case", action="append", dest="case_ids")
    eval_parser.add_argument("--include-candidates", action="store_true")
    eval_parser.add_argument("--judge-mode", choices=("enabled", "disabled", "auto"), default="auto")

    subcommands.add_parser("dashboard", help="Print local dashboard URLs")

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

    if args.command == "prototype":
        if args.prototype_command == "list":
            return apps.cli.prototype.prototype_list()
        if args.prototype_command == "register":
            return apps.cli.prototype.prototype_register(args.name)

    if args.command == "eval":
        return asyncio.run(
            apps.cli.evaluation.platform_eval(
                prototype_name=args.prototype_name,
                actor_id=args.actor,
                case_ids=args.case_ids,
                include_eval_candidates=args.include_candidates,
                judge_mode=args.judge_mode,
            )
        )

    if args.command == "dashboard":
        return apps.cli.dashboard.platform_dashboard()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())

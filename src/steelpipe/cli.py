"""Command line entry point."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from steelpipe import __version__
from steelpipe.environment import runtime_versions


def _env(_: argparse.Namespace) -> int:
    versions = runtime_versions()
    for name, found in versions.items():
        print(f"{name:<14}{found or 'MISSING'}")
    return 0 if all(versions.values()) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="steelpipe")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    env = commands.add_parser("env", help="show runtime versions, fail if a package is missing")
    env.set_defaults(handler=_env)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.handler(args)

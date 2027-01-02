"""Offline command-line entry point for Group Pulse."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from group_pulse.commands import CommandProcessor
from group_pulse.models import Actor
from group_pulse.service import PollService
from group_pulse.storage import SQLiteStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Group Pulse offline client")
    parser.add_argument("--db", default="group-pulse.sqlite3", help="SQLite database path")
    parser.add_argument("--group", default="local", help="group id")
    parser.add_argument("--user", default="local-user", help="user id")
    parser.add_argument("--moderator", action="store_true")
    parser.add_argument("--language", choices=["en", "zh"], default="en")
    parser.add_argument("command", nargs="*", help="/poll command, or omit for interactive mode")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = SQLiteStore(Path(args.db))
    try:
        processor = CommandProcessor(PollService(store), language=args.language)
        actor = Actor(args.user, args.group, is_moderator=args.moderator)
        if args.command:
            print(processor.handle(actor, " ".join(args.command)))
            return 0
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            if line in {"quit", "exit"}:
                break
            print(processor.handle(actor, line))
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())


"""Local Task Lantern command runner and demo."""

from __future__ import annotations

import argparse
from datetime import timedelta
from pathlib import Path
import tempfile

from main import TaskLanternPlugin
from task_lantern.commands import Role
from task_lantern.scheduling import utc_now


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run Task Lantern without AstrBot")
    parser.add_argument("--db", default="data/task_lantern.sqlite3", help="SQLite database path")
    parser.add_argument("--backup-dir", default="data/backups", help="JSON backup directory")
    parser.add_argument("--chat", default="local-demo", help="Chat/workspace identifier")
    parser.add_argument("--user", default="local-user", help="Actor identifier")
    parser.add_argument("--role", choices=["member", "admin"], default="member")
    parser.add_argument("--command", help="One command, such as '/task list'")
    parser.add_argument("--demo", action="store_true", help="Create and complete sample tasks")
    return parser


def run_demo(plugin: TaskLanternPlugin, chat: str, user: str) -> None:
    due = (utc_now() + timedelta(hours=2)).isoformat()
    print(plugin.handle_text(chat, user, f'/task add "Prepare demo" due="{due}" tags=demo'))
    print(plugin.handle_text(chat, user, '/task add "Review output" -- check the generated list'))
    print(plugin.handle_text(chat, user, '/task list all'))
    print(plugin.handle_text(chat, user, '/task done 1'))
    print(plugin.handle_text(chat, user, '/task stats'))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    plugin = TaskLanternPlugin(
        None,
        {
            "database_path": args.db,
            "backup_dir": args.backup_dir,
            "default_locale": "en",
            "default_timezone": "UTC",
            "allow_member_delete": args.role == "admin",
        },
    )
    try:
        if args.demo:
            run_demo(plugin, args.chat, args.user)
            return 0
        if not args.command:
            print("Provide --command or --demo. Example: --command '/task list'")
            return 2
        print(plugin.handle_text(args.chat, args.user, args.command, role=Role(args.role)))
        return 0
    finally:
        plugin.close()


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

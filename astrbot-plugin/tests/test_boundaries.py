from __future__ import annotations

import asyncio
from contextlib import redirect_stdout
from io import StringIO
from datetime import datetime, timedelta, timezone
import json
import tempfile
from pathlib import Path
import unittest

import main
from cli import main as cli_main
from task_lantern.commands import (
    CommandError,
    CommandName,
    RateLimitExceeded,
    RateLimiter,
    Role,
    authorize,
    parse_command,
)
from task_lantern.i18n import Translator, format_task
from task_lantern.models import Task, ValidationError
from task_lantern.scheduling import due_state, get_timezone, next_poll_deadline, parse_user_datetime
from task_lantern.service import TaskService
from task_lantern.storage import SQLiteStorage
from task_lantern.transfer import MAX_TRANSFER_TASKS, TransferError, export_to_file, import_from_file, validate_document


class CommandBoundaryTest(unittest.TestCase):
    def test_parser_and_permissions(self):
        command = parse_command('/task add "Write report" due=2027-01-01 tags=work,urgent -- include charts')
        self.assertEqual(command.name, CommandName.ADD)
        self.assertEqual(command.args, ("Write report",))
        self.assertEqual(command.details, "include charts")
        self.assertEqual(command.option("tags"), "work,urgent")
        listing = parse_command('/task list overdue mine project')
        self.assertEqual(listing.option("status"), "overdue")
        self.assertEqual(listing.option("mine"), "1")
        with self.assertRaises(CommandError):
            parse_command('/task done 0')
        with self.assertRaises(PermissionError):
            authorize(parse_command('/task import file.json'), Role.MEMBER)
        authorize(parse_command('/task delete 1'), Role.MEMBER, allow_member_delete=True)

    def test_rate_limit_with_injected_clock(self):
        now = [10.0]
        limiter = RateLimiter(2, 5, clock=lambda: now[0])
        limiter.check("room:user")
        limiter.check("room:user")
        with self.assertRaises(RateLimitExceeded) as ctx:
            limiter.check("room:user")
        self.assertGreater(ctx.exception.retry_after, 0)
        now[0] = 16
        limiter.check("room:user")

    def test_parser_rejects_empty_oversized_and_ambiguous_input(self):
        with self.assertRaises(CommandError):
            parse_command("/task " + ("x" * 4001))
        with self.assertRaises(CommandError):
            parse_command('/task add "unfinished')
        with self.assertRaises(CommandError):
            parse_command('/task list open done')
        with self.assertRaises(CommandError):
            parse_command('/task settings locale=en locale=zh')
        with self.assertRaises(CommandError):
            parse_command('/task add "x" -- ' + ("d" * 4001))
        with self.assertRaises(ValidationError):
            RateLimiter().check("")

    def test_custom_prefix_and_limiter_reset(self):
        self.assertEqual(parse_command("!task help", "!task").name, CommandName.HELP)
        self.assertIsNone(parse_command("/task help", "!task"))
        limiter = RateLimiter(1, 10, clock=lambda: 1.0)
        limiter.check("key")
        with self.assertRaises(RateLimitExceeded):
            limiter.check("key")
        limiter.clear("key")
        limiter.check("key")


class SchedulingTransferAdapterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.storage = SQLiteStorage(self.root / "db.sqlite3")
        self.service = TaskService(self.storage)

    def tearDown(self):
        self.storage.close()
        self.temp.cleanup()

    def test_timezone_and_due_boundaries(self):
        utc_value = parse_user_datetime("2027-01-01 09:30", "Asia/Shanghai")
        self.assertEqual(utc_value, datetime(2027, 1, 1, 1, 30, tzinfo=timezone.utc))
        explicit = parse_user_datetime("2027-01-01T09:30:00-05:00", "UTC")
        self.assertEqual(explicit.hour, 14)
        with self.assertRaises(ValidationError):
            get_timezone("Not/AZone")
        task = Task(None, 1, "due", creator="u", due_at=datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(due_state(task, now=datetime(2027, 1, 1, tzinfo=timezone.utc)), "due")
        self.assertEqual(due_state(task, now=datetime(2027, 1, 1, 0, 2, tzinfo=timezone.utc)), "overdue")
        last = datetime(2027, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(
            next_poll_deadline(last, 30, now=last).isoformat(),
            "2027-01-01T00:00:30+00:00",
        )
        with self.assertRaises(ValidationError):
            next_poll_deadline(last, 0)
        with self.assertRaises(ValidationError):
            parse_user_datetime("2027-03-14 02:30", "America/New_York")
        with self.assertRaises(ValidationError):
            parse_user_datetime("2027/01/01 09:00", "UTC")
        upcoming = Task(None, 1, "future", creator="u", due_at=datetime(2027, 1, 1, 0, 5, tzinfo=timezone.utc))
        done = Task(
            2, 1, "done", creator="u", status="done",
            completed_at=datetime(2027, 1, 1, tzinfo=timezone.utc),
            due_at=datetime(2026, 12, 31, tzinfo=timezone.utc),
        )
        self.assertEqual(due_state(upcoming, now=datetime(2027, 1, 1, tzinfo=timezone.utc)), "upcoming")
        self.assertEqual(due_state(done, now=datetime(2027, 1, 2, tzinfo=timezone.utc)), "none")

    def test_export_import_and_path_confinement(self):
        self.service.create_task("room", "alice", "Backup me")
        backup = self.root / "backups"
        path = export_to_file(self.service, "room", backup, "snapshot.json")
        self.assertTrue(path.exists())
        self.assertEqual(path.stat().st_mode & 0o077, 0)
        with self.assertRaises(TransferError):
            export_to_file(self.service, "room", backup, "../escape.json")
        self.service.delete_task("room", "alice", 1)
        count = import_from_file(self.service, "room", "alice", backup, "snapshot.json", replace=False)
        self.assertEqual(count, 1)
        self.assertEqual(len(self.service.list_tasks("room")), 1)
        malformed = backup / "bad.json"
        malformed.write_text(json.dumps({"format": "bad"}), encoding="utf-8")
        with self.assertRaises(TransferError):
            import_from_file(self.service, "room", "alice", backup, "bad.json")
        malformed.write_text(json.dumps({
            "format": "task-lantern", "version": 1,
            "workspace": {"chat_id": "room", "locale": "en", "timezone": "UTC"},
            "tasks": [{"id": 1, "title": "x", "details": "", "creator": "u", "tags": [1],
                        "status": "open", "created_at": None, "updated_at": "bad"}]
        }), encoding="utf-8")
        with self.assertRaises(TransferError):
            import_from_file(self.service, "room", "alice", backup, "bad.json")
        outside = self.root / "outside"
        outside.mkdir()
        link = backup / "linked"
        link.symlink_to(outside, target_is_directory=True)
        with self.assertRaises(TransferError):
            export_to_file(self.service, "room", backup, "linked/file.json")
        file_as_dir = self.root / "not-a-directory"
        file_as_dir.write_text("file", encoding="utf-8")
        with self.assertRaises(TransferError):
            export_to_file(self.service, "room", file_as_dir, "x.json")

        done = self.service.create_task("room", "alice", "Done backup")
        self.service.complete_task("room", "alice", done.id)
        done_snapshot = export_to_file(self.service, "room", backup, "done.json")
        self.service.delete_task("room", "alice", done.id)
        imported = import_from_file(self.service, "room", "alice", backup, done_snapshot.name, replace=True)
        self.assertEqual(imported, 2)
        self.assertEqual(sum(task.is_done for task in self.service.list_tasks("room")), 1)

    def test_transfer_rejects_other_chat_and_boolean_version(self):
        payload = {
            "format": "task-lantern", "version": True,
            "workspace": {"chat_id": "other", "locale": "en", "timezone": "UTC"},
            "tasks": [],
        }
        with self.assertRaises(TransferError):
            validate_document(payload, expected_chat_id="room")
        payload["version"] = 1
        with self.assertRaises(TransferError):
            validate_document(payload, expected_chat_id="room")

    def test_transfer_count_and_byte_limits(self):
        workspace = {"chat_id": "room", "locale": "en", "timezone": "UTC"}
        task = {
            "id": 1, "title": "x", "details": "", "creator": "u", "tags": [],
            "status": "open", "created_at": "2027-01-01T00:00:00Z",
            "updated_at": "2027-01-01T00:00:00Z", "due_at": None, "completed_at": None,
        }
        with self.assertRaises(TransferError):
            validate_document({"format": "task-lantern", "version": 1, "workspace": workspace,
                               "tasks": [dict(task, id=index) for index in range(1, MAX_TRANSFER_TASKS + 2)]})
        oversized = self.root / "backups" / "oversized.json"
        oversized.parent.mkdir(parents=True, exist_ok=True)
        oversized.write_bytes(b"{" + b"x" * (5 * 1024 * 1024) + b"}")
        with self.assertRaises(TransferError):
            import_from_file(self.service, "room", "alice", self.root / "backups", "oversized.json")

    def test_adapter_fallback_and_i18n(self):
        self.assertFalse(main.ASTRBOT_AVAILABLE)
        plugin = main.TaskLanternPlugin(None, {"database_path": str(self.root / "adapter.sqlite3")})
        try:
            self.assertIn("Created", plugin.handle_text("room", "alice", '/task add "Adapter task"'))
            self.assertIn("Total 1", plugin.handle_text("room", "alice", "/task stats"))
            self.assertIn("Error", plugin.handle_text("room", "alice", "/task import snapshot.json"))
            self.assertIn("Error", plugin.handle_text("room", "alice", "/task unknown"))
        finally:
            plugin.close()
        task = Task(None, 1, "中文", creator="u")
        self.assertIn("中文", format_task(task, Translator("zh")))
        self.assertEqual(Translator("fr").text("missing-key"), "missing-key")

        class Event:
            group_id = "event-room"
            sender_id = "event-user"
            message = "/task stats"

            async def send(self, message):
                self.sent = message

        plugin = main.TaskLanternPlugin(None, {"database_path": str(self.root / "event.sqlite3")})
        try:
            event = Event()
            result = asyncio.run(plugin.task_command(event))
            self.assertIn("Total 0", result)
            self.assertEqual(event.sent, result)
        finally:
            plugin.close()

    def test_adapter_config_validation(self):
        invalid_configs = (
            {"allow_member_delete": "yes"},
            {"rate_limit_count": 0},
            {"rate_limit_window_seconds": 0},
            {"poll_interval_seconds": 1},
            {"command_prefix": "bad prefix"},
            {"default_timezone": "Not/AZone"},
        )
        for config in invalid_configs:
            with self.subTest(config=config):
                with self.assertRaises(ValidationError):
                    main.TaskLanternPlugin(None, config)

    def test_cli_one_shot_command(self):
        output = StringIO()
        with redirect_stdout(output):
            code = cli_main([
                "--db", str(self.root / "cli.sqlite3"),
                "--backup-dir", str(self.root / "cli-backups"),
                "--command", "/task stats",
            ])
        self.assertEqual(code, 0)
        self.assertIn("Total 0", output.getvalue())


if __name__ == "__main__":
    unittest.main()

from __future__ import annotations

from datetime import datetime, timezone
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import unittest

from task_lantern.models import Task, TaskStatus, ValidationError, Workspace
from task_lantern.service import PermissionDenied, TaskService
from task_lantern.storage import SQLiteStorage, StorageError


class ModelsTest(unittest.TestCase):
    def test_task_validation_and_transition(self):
        with self.assertRaises(ValidationError):
            Task(None, 1, "", creator="alice")
        with self.assertRaises(ValidationError):
            Task(None, 1, "x", creator="alice", tags=("bad tag",))
        task = Task(None, 1, "Ship", creator="alice", tags=("Release", "release"))
        self.assertEqual(task.tags, ("release",))
        done = task.with_status(TaskStatus.DONE, datetime(2027, 1, 1, tzinfo=timezone.utc))
        self.assertTrue(done.is_done)
        self.assertIsNotNone(done.completed_at)
        self.assertEqual(done.with_status(TaskStatus.OPEN).status, TaskStatus.OPEN)

    def test_workspace_validation(self):
        self.assertEqual(Workspace(None, "chat", "zh", "Asia/Shanghai").locale, "zh")
        with self.assertRaises(ValidationError):
            Workspace(None, "chat", "fr", "UTC")

    def test_model_size_and_control_character_limits(self):
        with self.assertRaises(ValidationError):
            Task(None, 1, "x" * 201, creator="alice")
        with self.assertRaises(ValidationError):
            Task(None, 1, "x", details="x" * 4001, creator="alice")
        with self.assertRaises(ValidationError):
            Task(None, 1, "x", creator="alice", tags=tuple(str(i) for i in range(21)))
        with self.assertRaises(ValidationError):
            Task(None, 1, "bad\x00title", creator="alice")


class StorageServiceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.storage = SQLiteStorage(Path(self.temp.name) / "tasks.sqlite3")
        self.service = TaskService(self.storage)

    def tearDown(self):
        self.storage.close()
        self.temp.cleanup()

    def test_migration_and_workspace_isolation(self):
        first = self.service.create_task("room-a", "alice", "Alpha")
        self.service.create_task("room-b", "bob", "Beta")
        self.assertEqual([task.title for task in self.service.list_tasks("room-a")], ["Alpha"])
        self.assertEqual(self.storage.task_stats(first.workspace_id), {"open": 1, "done": 0, "total": 1})
        version = self.storage._connection.execute("SELECT version FROM schema_meta").fetchone()[0]
        self.assertEqual(version, 2)

    def test_status_idempotency_and_delete_permissions(self):
        task = self.service.create_task("room", "alice", "Alpha")
        done = self.service.complete_task("room", "bob", task.id)
        again = self.service.complete_task("room", "bob", task.id)
        self.assertEqual(done.completed_at, again.completed_at)
        with self.assertRaises(PermissionDenied):
            self.service.delete_task("room", "bob", task.id)
        self.assertTrue(self.service.delete_task("room", "alice", task.id))
        self.assertFalse(self.service.delete_task("room", "alice", task.id))

    def test_create_event_is_committed_with_task(self):
        task = self.service.create_task("room", "alice", "Audited")
        events = self.storage._connection.execute(
            "SELECT action, task_id FROM events WHERE workspace_id = ? ORDER BY id", (task.workspace_id,)
        ).fetchall()
        self.assertEqual([(row[0], row[1]) for row in events], [("create", task.id)])

    def test_service_rejects_unknown_setting_timezone(self):
        with self.assertRaises(ValidationError):
            self.service.update_settings("room", "alice", locale="en", timezone_name="No/SuchZone")

    def test_search_and_settings(self):
        self.service.create_task("room", "alice", "Budget_100%", details="finance review")
        self.service.create_task("room", "alice", "Other")
        self.assertEqual(len(self.service.list_tasks("room", query="Budget_100%")), 1)
        updated = self.service.update_settings("room", "alice", locale="zh", timezone_name="Asia/Shanghai")
        self.assertEqual((updated.locale, updated.timezone_name), ("zh", "Asia/Shanghai"))
        with self.assertRaises(ValidationError):
            self.service.list_tasks("room", limit=0)
        with self.assertRaises(ValidationError):
            self.service.list_tasks("room", query="x" * 201)

    def test_atomic_status_transition_under_concurrency(self):
        task = self.service.create_task("room", "alice", "Race-safe")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda _: self.service.complete_task("room", "worker", task.id), range(8)))
        self.assertTrue(all(result.is_done for result in results))
        events = self.storage._connection.execute(
            "SELECT action FROM events WHERE workspace_id = ? ORDER BY id", (task.workspace_id,)
        ).fetchall()
        self.assertEqual([row[0] for row in events].count("status:done"), 1)

    def test_replacement_rolls_back_on_invalid_sequence(self):
        original = self.service.create_task("room", "alice", "Keep me")
        valid = Task(10, original.workspace_id, "New", creator="alice")
        invalid = Task(11, original.workspace_id + 100, "Wrong room", creator="alice")
        with self.assertRaises(ValidationError):
            self.storage.replace_workspace_tasks(original.workspace_id, [valid, invalid], "alice")
        self.assertEqual([task.title for task in self.service.list_tasks("room")], ["Keep me"])
        duplicate_a = Task(20, original.workspace_id, "A", creator="alice")
        duplicate_b = Task(20, original.workspace_id, "B", creator="alice")
        with self.assertRaises(StorageError):
            self.storage.replace_workspace_tasks(original.workspace_id, [duplicate_a, duplicate_b], "alice")
        self.assertEqual([task.title for task in self.service.list_tasks("room")], ["Keep me"])

    def test_concurrent_settings_updates_keep_valid_rows(self):
        self.service.workspace("room")
        values = [("en", "UTC"), ("zh", "Asia/Shanghai")] * 4
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(
                lambda pair: self.service.update_settings("room", "admin", locale=pair[0], timezone_name=pair[1]),
                values,
            ))
        workspace = self.service.workspace("room")
        self.assertIn(workspace.locale, {"en", "zh"})
        self.assertIn(workspace.timezone_name, {"UTC", "Asia/Shanghai"})


if __name__ == "__main__":
    unittest.main()

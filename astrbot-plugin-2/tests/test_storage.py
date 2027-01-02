import sqlite3
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from group_pulse.models import Poll, PollOption, PollStatus, Vote
from group_pulse.storage import SQLiteStore


class StorageTests(unittest.TestCase):
    def poll(self, poll_id="p1"):
        return Poll(poll_id, "g1", "u1", "Question", (PollOption("A"), PollOption("B")), created_at=datetime.now(timezone.utc))

    def test_create_get_poll_round_trip(self):
        store = SQLiteStore(":memory:")
        poll = self.poll()
        store.create_poll(poll)
        self.assertEqual(store.get_poll("p1"), poll)

    def test_vote_upsert_keeps_one_vote(self):
        store = SQLiteStore(":memory:")
        store.create_poll(self.poll())
        store.upsert_vote(Vote("p1", "g1", "u2", 0))
        store.upsert_vote(Vote("p1", "g1", "u2", 1))
        self.assertEqual(store.vote_counts("p1"), {1: 1})

    def test_atomic_vote_rejects_vote_after_close(self):
        store = SQLiteStore(":memory:")
        store.create_poll(self.poll())
        now = datetime.now(timezone.utc)
        self.assertEqual(store.close_poll("p1", now), "closed")
        outcome = store.cast_vote(Vote("p1", "g1", "u2", 0, now), now)
        self.assertEqual(outcome, "closed")
        self.assertEqual(store.vote_counts("p1"), {})

    def test_legacy_upsert_vote_also_enforces_open_status(self):
        store = SQLiteStore(":memory:")
        store.create_poll(self.poll())
        store.close_poll("p1", datetime.now(timezone.utc))
        with self.assertRaises(ValueError):
            store.upsert_vote(Vote("p1", "g1", "u2", 0))

    def test_atomic_schedule_advance_rolls_back_with_poll_insert_failure(self):
        from group_pulse.models import Schedule, Recurrence
        schedule = Schedule(
            "s1", "g1", "u1", "Q", (PollOption("A"), PollOption("B")), Recurrence.DAILY,
            "12:00", "UTC", datetime(2025, 1, 1, 12, tzinfo=timezone.utc),
        )
        store = SQLiteStore(":memory:")
        store.create_schedule(schedule)
        duplicate = self.poll("p1")
        store.create_poll(duplicate)
        with self.assertRaises(sqlite3.IntegrityError):
            store.create_poll_and_advance_schedule(
                duplicate, "s1", schedule.next_run, datetime(2025, 1, 2, 12, tzinfo=timezone.utc)
            )
        self.assertEqual(store.get_schedule("s1").next_run, schedule.next_run)

    def test_status_update(self):
        store = SQLiteStore(":memory:")
        store.create_poll(self.poll())
        store.update_poll_status("p1", PollStatus.CLOSED, datetime.now(timezone.utc))
        self.assertEqual(store.get_poll("p1").status, PollStatus.CLOSED)

    def test_backup_is_readable(self):
        with tempfile.TemporaryDirectory() as directory:
            source = SQLiteStore(Path(directory) / "source.db")
            source.create_poll(self.poll())
            target = Path(directory) / "backup.db"
            source.backup(target)
            copy = SQLiteStore(target)
            self.assertEqual(copy.get_poll("p1").question, "Question")

    def test_migration_reaches_latest_version(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "migration.db"
            store = SQLiteStore(path)
            store.connection.execute("UPDATE schema_version SET version = 1")
            store.connection.commit()
            store.close()
            reopened = SQLiteStore(path)
            self.assertEqual(reopened.connection.execute("SELECT version FROM schema_version").fetchone()[0], 2)
            indexes = {row["name"] for row in reopened.connection.execute("PRAGMA index_list(votes)")}
            self.assertIn("votes_poll", indexes)

    def test_snapshot_contains_votes(self):
        store = SQLiteStore(":memory:")
        store.create_poll(self.poll())
        store.upsert_vote(Vote("p1", "g1", "u2", 1))
        self.assertEqual(store.snapshot()["polls"][0]["votes"][0]["voter_id"], "u2")


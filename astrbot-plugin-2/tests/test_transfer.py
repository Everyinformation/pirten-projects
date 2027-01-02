import json
import unittest
from datetime import datetime, timezone

from group_pulse.models import Actor, Poll, PollOption
from group_pulse.storage import SQLiteStore
from group_pulse.transfer import TransferError, export_json, import_document, validate_document


class TransferTests(unittest.TestCase):
    def setUp(self):
        self.store = SQLiteStore(":memory:")
        self.poll = Poll("p1", "g1", "u1", "Q", (PollOption("A"), PollOption("B")), created_at=datetime.now(timezone.utc))
        self.store.create_poll(self.poll)

    def test_export_import_round_trip(self):
        document = json.loads(export_json(self.store, "g1"))
        target = SQLiteStore(":memory:")
        self.assertEqual(import_document(target, document, Actor("u1", "g1")), (1, 0))
        self.assertEqual(target.get_poll("p1").question, "Q")

    def test_invalid_version_rejected(self):
        with self.assertRaises(TransferError):
            validate_document({"schema_version": 999, "polls": [], "schedules": []})

    def test_malformed_null_timestamp_is_rejected(self):
        document = json.loads(export_json(self.store))
        document["polls"][0]["created_at"] = None
        with self.assertRaises(TransferError):
            validate_document(document)

    def test_invalid_schedule_timezone_is_rejected(self):
        document = json.loads(export_json(self.store))
        document["schedules"] = [{
            "schedule_id": "s1", "group_id": "g1", "creator_id": "u1", "question": "Q",
            "options": ["A", "B"], "recurrence": "daily", "local_time": "12:00",
            "timezone_name": "Mars/Phobos", "next_run": datetime.now(timezone.utc).isoformat(), "active": True,
        }]
        with self.assertRaises(TransferError):
            validate_document(document)

    def test_non_integer_vote_index_is_rejected(self):
        document = json.loads(export_json(self.store))
        document["polls"][0]["votes"] = [{
            "poll_id": "p1", "group_id": "g1", "voter_id": "u2", "option_index": "0",
            "created_at": datetime.now(timezone.utc).isoformat(),
        }]
        with self.assertRaises(TransferError):
            validate_document(document)

    def test_duplicate_voters_are_rejected_before_database_write(self):
        document = json.loads(export_json(self.store))
        vote = {
            "poll_id": "p1", "group_id": "g1", "voter_id": "u2", "option_index": 0,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        document["polls"][0]["votes"] = [vote, dict(vote)]
        with self.assertRaises(TransferError):
            validate_document(document)

    def test_non_moderator_cannot_import_other_group(self):
        document = json.loads(export_json(self.store))
        with self.assertRaises(TransferError):
            import_document(SQLiteStore(":memory:"), document, Actor("u2", "other"))

    def test_non_creator_cannot_import_same_group_record(self):
        document = json.loads(export_json(self.store))
        with self.assertRaises(TransferError):
            import_document(SQLiteStore(":memory:"), document, Actor("u2", "g1"))

    def test_moderator_can_import_other_group(self):
        document = json.loads(export_json(self.store))
        target = SQLiteStore(":memory:")
        self.assertEqual(import_document(target, document, Actor("mod", "other", is_moderator=True)), (1, 0))

    def test_import_is_atomic_on_duplicate(self):
        document = json.loads(export_json(self.store))
        target = SQLiteStore(":memory:")
        with self.assertRaises(Exception):
            import_document(target, {**document, "polls": document["polls"] + document["polls"]}, Actor("u1", "g1"))
        self.assertEqual(target.list_polls("g1"), [])


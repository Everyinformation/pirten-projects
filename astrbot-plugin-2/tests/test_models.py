import unittest
from datetime import datetime, timezone

from group_pulse.models import Actor, Poll, PollOption, Vote


class ModelTests(unittest.TestCase):
    def test_actor_rejects_bad_id(self):
        with self.assertRaises(ValueError):
            Actor("bad id", "group")

    def test_poll_requires_two_options(self):
        with self.assertRaises(ValueError):
            Poll("p1", "g1", "u1", "Question", (PollOption("only"),))

    def test_poll_rejects_duplicate_options(self):
        with self.assertRaises(ValueError):
            Poll("p1", "g1", "u1", "Question", (PollOption("A"), PollOption("a")))

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            Vote("p1", "g1", "u1", 0, datetime.now())

    def test_datetimes_normalize_to_utc(self):
        from datetime import timedelta
        value = datetime(2025, 1, 1, 10, tzinfo=timezone(timedelta(hours=2)))
        vote = Vote("p1", "g1", "u1", 0, value)
        self.assertEqual(vote.created_at.tzinfo, timezone.utc)
        self.assertEqual(vote.created_at.hour, 8)


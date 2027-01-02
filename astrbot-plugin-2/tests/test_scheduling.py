import unittest
from datetime import datetime, timezone

from group_pulse.models import Recurrence
from group_pulse.scheduling import due, next_occurrence, parse_timezone, resolve_local


class SchedulingTests(unittest.TestCase):
    def test_daily_next_occurrence(self):
        after = datetime(2025, 1, 1, 12, tzinfo=timezone.utc)
        result = next_occurrence(after, Recurrence.DAILY, "09:00", "UTC")
        self.assertEqual(result, datetime(2025, 1, 2, 9, tzinfo=timezone.utc))

    def test_weekly_next_occurrence(self):
        after = datetime(2025, 1, 1, 12, tzinfo=timezone.utc)
        result = next_occurrence(after, Recurrence.WEEKLY, "13:00", "UTC")
        self.assertEqual(result, datetime(2025, 1, 1, 13, tzinfo=timezone.utc))

    def test_invalid_timezone(self):
        with self.assertRaises(ValueError):
            parse_timezone("../../etc")

    def test_dst_nonexistent_time_rejected(self):
        zone = parse_timezone("America/New_York")
        with self.assertRaises(ValueError):
            resolve_local(datetime(2025, 3, 9, 2, 30), zone)

    def test_due_normalizes_timezones(self):
        self.assertTrue(due(datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc), datetime(2024, 12, 31, 19, tzinfo=parse_timezone("America/New_York"))))


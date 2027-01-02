import unittest
from datetime import datetime, timedelta, timezone

from group_pulse.models import Actor, PollStatus, Recurrence
from group_pulse.service import NotFound, PermissionDenied, PollService, ServiceError
from group_pulse.storage import SQLiteStore


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2025, 1, 1, 12, tzinfo=timezone.utc)
        self.store = SQLiteStore(":memory:")
        counter = iter(range(1, 20))
        self.service = PollService(self.store, clock=lambda: self.now, id_factory=lambda prefix: f"{prefix}{next(counter)}")
        self.owner = Actor("owner", "group")
        self.member = Actor("member", "group")

    def test_create_and_vote(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"])
        self.service.vote(self.member, poll.poll_id, 0)
        self.assertEqual(self.service.results(self.owner, poll.poll_id)[1], {0: 1})

    def test_vote_can_change_choice(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"])
        self.service.vote(self.member, poll.poll_id, 0)
        self.service.vote(self.member, poll.poll_id, 1)
        self.assertEqual(self.service.results(self.owner, poll.poll_id)[1], {1: 1})

    def test_other_group_cannot_read(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"])
        with self.assertRaises(NotFound):
            self.service.get_poll_for_actor(Actor("x", "other"), poll.poll_id)

    def test_only_owner_or_moderator_closes(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"])
        with self.assertRaises(PermissionDenied):
            self.service.close(self.member, poll.poll_id)
        closed = self.service.close(Actor("mod", "group", is_moderator=True), poll.poll_id)
        self.assertEqual(closed.status, PollStatus.CLOSED)

    def test_deadline_expires(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"], deadline_minutes=1)
        self.now += timedelta(minutes=2)
        with self.assertRaises(ServiceError):
            self.service.vote(self.member, poll.poll_id, 0)
        self.assertEqual(self.store.get_poll(poll.poll_id).status, PollStatus.EXPIRED)

    def test_anonymous_results_hide_voters(self):
        poll = self.service.create_poll(self.owner, "Q", ["A", "B"], anonymous=True)
        self.service.vote(self.member, poll.poll_id, 0)
        self.assertEqual(self.service.results(self.owner, poll.poll_id)[2], [])

    def test_schedule_creates_due_poll(self):
        schedule = self.service.create_schedule(self.owner, "Q", ["A", "B"], Recurrence.DAILY, "12:01", "UTC")
        self.now = schedule.next_run + timedelta(seconds=1)
        created = self.service.run_due_schedules()
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0].schedule_id, schedule.schedule_id)

    def test_cancel_schedule_permission(self):
        schedule = self.service.create_schedule(self.owner, "Q", ["A", "B"], Recurrence.DAILY, "12:01", "UTC")
        with self.assertRaises(PermissionDenied):
            self.service.cancel_schedule(self.member, schedule.schedule_id)
        self.service.cancel_schedule(self.owner, schedule.schedule_id)
        self.assertFalse(self.store.get_schedule(schedule.schedule_id).active)

    def test_due_schedule_is_claimed_once(self):
        schedule = self.service.create_schedule(self.owner, "Q", ["A", "B"], Recurrence.DAILY, "12:01", "UTC")
        self.now = schedule.next_run + timedelta(seconds=1)
        first = self.service.run_due_schedules()
        second = self.service.run_due_schedules()
        self.assertEqual(len(first), 1)
        self.assertEqual(second, [])

    def test_delayed_weekly_schedule_keeps_original_weekday(self):
        schedule = self.service.create_schedule(self.owner, "Q", ["A", "B"], Recurrence.WEEKLY, "12:01", "UTC")
        original_weekday = schedule.next_run.weekday()
        self.now = schedule.next_run + timedelta(days=8)
        self.assertEqual(len(self.service.run_due_schedules()), 1)
        next_run = self.store.get_schedule(schedule.schedule_id).next_run
        self.assertEqual(next_run.weekday(), original_weekday)


"""Business rules for polls and schedules."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import uuid

from .models import Actor, Poll, PollOption, PollStatus, Recurrence, Schedule, Vote, utc_now
from .scheduling import next_occurrence
from .storage import SQLiteStore


class ServiceError(Exception):
    """Expected domain-level failure."""


class NotFound(ServiceError):
    pass


class PermissionDenied(ServiceError):
    pass


class PollService:
    def __init__(self, store: SQLiteStore, clock=utc_now, id_factory=None) -> None:
        self.store = store
        self.clock = clock
        self.id_factory = id_factory or (lambda prefix: f"{prefix}-{uuid.uuid4().hex[:12]}")

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("clock must return timezone-aware datetime")
        return value.astimezone(timezone.utc)

    def create_poll(
        self, actor: Actor, question: str, option_labels: list[str] | tuple[str, ...],
        deadline_minutes: int | None = None, anonymous: bool = False, schedule_id: str | None = None,
    ) -> Poll:
        created_at = self._now()
        deadline = None
        if deadline_minutes is not None:
            if not isinstance(deadline_minutes, int) or isinstance(deadline_minutes, bool) or not 1 <= deadline_minutes <= 60 * 24 * 30:
                raise ServiceError("deadline must be between 1 minute and 30 days")
            deadline = created_at + timedelta(minutes=deadline_minutes)
        poll = Poll(
            poll_id=self.id_factory("p"), group_id=actor.group_id, creator_id=actor.user_id,
            question=question, options=tuple(PollOption(label) for label in option_labels),
            anonymous=bool(anonymous), created_at=created_at, deadline=deadline, schedule_id=schedule_id,
        )
        self.store.create_poll(poll)
        return poll

    def get_poll_for_actor(self, actor: Actor, poll_id: str) -> Poll:
        poll = self.store.get_poll(poll_id)
        if poll is None or poll.group_id != actor.group_id:
            raise NotFound("poll not found")
        return self._refresh_expiry(poll)

    def _refresh_expiry(self, poll: Poll) -> Poll:
        if poll.status is PollStatus.OPEN and poll.deadline and self._now() >= poll.deadline:
            self.store.expire_poll_if_due(poll.poll_id, self._now())
            refreshed = self.store.get_poll(poll.poll_id)
            if refreshed:
                return refreshed
        return poll

    def vote(self, actor: Actor, poll_id: str, option_index: int) -> Vote:
        poll = self.get_poll_for_actor(actor, poll_id)
        if poll.status is not PollStatus.OPEN:
            raise ServiceError("poll is closed")
        if not 0 <= option_index < len(poll.options):
            raise ServiceError("option does not exist")
        vote = Vote(poll_id, actor.group_id, actor.user_id, option_index, self._now())
        outcome = self.store.cast_vote(vote, self._now())
        if outcome == "missing" or outcome == "group":
            raise NotFound("poll not found")
        if outcome == "invalid_option":
            raise ServiceError("option does not exist")
        if outcome == "expired":
            raise ServiceError("poll has expired")
        if outcome != "ok":
            raise ServiceError("poll is closed")
        return vote

    def results(self, actor: Actor, poll_id: str) -> tuple[Poll, dict[int, int], list[Vote]]:
        poll = self.get_poll_for_actor(actor, poll_id)
        counts, votes = self.store.poll_results(poll_id)
        return poll, counts, ([] if poll.anonymous else votes)

    def close(self, actor: Actor, poll_id: str) -> Poll:
        poll = self.get_poll_for_actor(actor, poll_id)
        if actor.user_id != poll.creator_id and not actor.is_moderator:
            raise PermissionDenied("only creator or moderator can close poll")
        if poll.status is PollStatus.OPEN:
            outcome = self.store.close_poll(poll_id, self._now())
            if outcome == "expired":
                raise ServiceError("poll has expired")
        return self.store.get_poll(poll_id) or poll

    def list(self, actor: Actor, status: PollStatus | None = None) -> list[Poll]:
        polls = self.store.list_polls(actor.group_id, status)
        return [self._refresh_expiry(poll) for poll in polls]

    def create_schedule(
        self, actor: Actor, question: str, option_labels: list[str] | tuple[str, ...],
        recurrence: Recurrence, local_time: str, timezone_name: str,
    ) -> Schedule:
        now = self._now()
        next_run = next_occurrence(now, recurrence, local_time, timezone_name)
        schedule = Schedule(
            schedule_id=self.id_factory("s"), group_id=actor.group_id, creator_id=actor.user_id,
            question=question, options=tuple(PollOption(label) for label in option_labels),
            recurrence=recurrence, local_time=local_time, timezone_name=timezone_name, next_run=next_run,
        )
        self.store.create_schedule(schedule)
        return schedule

    def list_schedules(self, actor: Actor) -> list[Schedule]:
        return self.store.list_schedules(actor.group_id)

    def cancel_schedule(self, actor: Actor, schedule_id: str) -> None:
        schedule = self.store.get_schedule(schedule_id)
        if schedule is None or schedule.group_id != actor.group_id:
            raise NotFound("schedule not found")
        if actor.user_id != schedule.creator_id and not actor.is_moderator:
            raise PermissionDenied("only creator or moderator can cancel schedule")
        self.store.deactivate_schedule(schedule_id)

    def run_due_schedules(self) -> list[Poll]:
        now = self._now()
        created: list[Poll] = []
        for schedule in self.store.due_schedules(now):
            replacement = next_occurrence(schedule.next_run, schedule.recurrence, schedule.local_time, schedule.timezone_name)
            while replacement <= now:
                replacement = next_occurrence(replacement, schedule.recurrence, schedule.local_time, schedule.timezone_name)
            poll = Poll(
                poll_id=self.id_factory("p"), group_id=schedule.group_id, creator_id=schedule.creator_id,
                question=schedule.question, options=schedule.options, created_at=self._now(),
                schedule_id=schedule.schedule_id,
            )
            if self.store.create_poll_and_advance_schedule(poll, schedule.schedule_id, schedule.next_run, replacement):
                created.append(poll)
        return created


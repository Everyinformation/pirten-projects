"""Timezone-aware scheduling primitives with no background thread or host dependency."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Iterable, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import Task, ValidationError


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def get_timezone(name: str) -> ZoneInfo:
    if not isinstance(name, str) or not name or len(name) > 64 or "\x00" in name:
        raise ValidationError("invalid timezone")
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError("unknown timezone") from exc


def _roundtrip_matches(local: datetime, zone: ZoneInfo) -> bool:
    utc_value = local.astimezone(timezone.utc)
    return utc_value.astimezone(zone).replace(tzinfo=None) == local.replace(tzinfo=None)


def parse_user_datetime(value: str, timezone_name: str, *, now: Optional[datetime] = None) -> datetime:
    """Parse ISO input or common local forms and return UTC.

    Local forms are ``YYYY-MM-DD``, ``YYYY-MM-DD HH:MM`` and
    ``YYYY-MM-DD HH:MM:SS``. A date-only value means midnight in the workspace
    timezone. Naive times that fall into a DST gap are rejected.
    """
    if not isinstance(value, str) or not value.strip() or len(value) > 80:
        raise ValidationError("invalid due datetime")
    text = value.strip()
    zone = get_timezone(timezone_name)
    parsed: datetime
    try:
        candidate = text[:-1] + "+00:00" if text.endswith("Z") else text
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        parsed = None  # type: ignore[assignment]
    if parsed is not None:
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            local = parsed.replace(tzinfo=zone)
            if not _roundtrip_matches(local, zone):
                raise ValidationError("due datetime falls in a daylight-saving gap")
            parsed = local
        return parsed.astimezone(timezone.utc).replace(microsecond=0)
    formats = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d")
    for pattern in formats:
        try:
            local_naive = datetime.strptime(text, pattern)
            local = local_naive.replace(tzinfo=zone)
            if not _roundtrip_matches(local, zone):
                raise ValidationError("due datetime falls in a daylight-saving gap")
            return local.astimezone(timezone.utc).replace(microsecond=0)
        except ValueError:
            continue
    raise ValidationError("use YYYY-MM-DD HH:MM or an ISO datetime")


def format_user_datetime(value: Optional[datetime], timezone_name: str, *, include_seconds: bool = False) -> str:
    if value is None:
        return ""
    zone = get_timezone(timezone_name)
    local = value.astimezone(zone)
    return local.strftime("%Y-%m-%d %H:%M:%S" if include_seconds else "%Y-%m-%d %H:%M")


def due_state(task: Task, *, now: Optional[datetime] = None) -> str:
    if task.due_at is None or task.is_done:
        return "none"
    reference = now or utc_now()
    if reference.tzinfo is None or reference.utcoffset() is None:
        raise ValidationError("now must include a timezone")
    delta = task.due_at.astimezone(timezone.utc) - reference.astimezone(timezone.utc)
    if delta.total_seconds() < 0:
        return "overdue"
    if delta <= timedelta(minutes=1):
        return "due"
    return "upcoming"


def due_tasks(tasks: Iterable[Task], *, now: Optional[datetime] = None) -> list[Task]:
    reference = now or utc_now()
    return [task for task in tasks if due_state(task, now=reference) in {"overdue", "due"}]


def next_poll_deadline(last_poll: datetime, interval_seconds: float, *, now: Optional[datetime] = None) -> datetime:
    if last_poll.tzinfo is None or last_poll.utcoffset() is None:
        raise ValidationError("last poll must include a timezone")
    if interval_seconds <= 0 or interval_seconds > 86400:
        raise ValidationError("poll interval must be between 0 and 86400 seconds")
    deadline = last_poll.astimezone(timezone.utc) + timedelta(seconds=interval_seconds)
    reference = (now or utc_now()).astimezone(timezone.utc)
    return max(deadline, reference)


def reminder_key(task: Task) -> str:
    if task.id is None:
        raise ValidationError("reminders require a persisted task")
    return f"{task.workspace_id}:{task.id}:{task.due_at.isoformat() if task.due_at else 'none'}"

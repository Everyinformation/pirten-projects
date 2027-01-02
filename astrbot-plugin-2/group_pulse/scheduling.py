"""Pure, injectable scheduling and timezone helpers."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import Recurrence


def parse_timezone(name: str) -> ZoneInfo:
    if not name or name.startswith(("/", "..")) or ".." in name.split("/"):
        raise ValueError("invalid timezone")
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("unknown timezone") from exc


def resolve_local(local: datetime, zone: ZoneInfo) -> datetime:
    """Convert a naive local datetime to UTC, rejecting nonexistent DST times."""
    if local.tzinfo is not None:
        local = local.replace(tzinfo=None)
    candidate = local.replace(tzinfo=zone, fold=0)
    round_trip = candidate.astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
    if round_trip != local:
        raise ValueError("local time does not exist in timezone")
    return candidate.astimezone(timezone.utc)


def next_occurrence(
    after: datetime,
    recurrence: Recurrence,
    local_time: str,
    timezone_name: str,
) -> datetime:
    """Return the first recurrence strictly after an aware UTC or local instant."""
    if after.tzinfo is None or after.utcoffset() is None:
        raise ValueError("after must be timezone-aware")
    zone = parse_timezone(timezone_name)
    hour, minute = (int(part) for part in local_time.split(":", 1))
    local_after = after.astimezone(zone)
    candidate_date = local_after.date()
    if recurrence is Recurrence.DAILY:
        step = timedelta(days=1)
    elif recurrence is Recurrence.WEEKLY:
        step = timedelta(days=7)
    else:
        raise ValueError("unsupported recurrence")
    while True:
        candidate_local = datetime.combine(candidate_date, time(hour, minute))
        candidate_utc = resolve_local(candidate_local, zone)
        if candidate_utc > after.astimezone(timezone.utc):
            return candidate_utc
        candidate_date += step


def due(now: datetime, next_run: datetime) -> bool:
    if now.tzinfo is None or next_run.tzinfo is None:
        raise ValueError("timestamps must be timezone-aware")
    return now.astimezone(timezone.utc) >= next_run.astimezone(timezone.utc)


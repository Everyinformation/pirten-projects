"""Validated JSON import and export."""

from __future__ import annotations

from datetime import datetime
import json
from typing import Any

from .models import Actor, Poll, PollOption, PollStatus, Recurrence, Schedule, Vote
from .scheduling import parse_timezone
from .storage import SCHEMA_VERSION, SQLiteStore


class TransferError(ValueError):
    pass


def _object(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise TransferError(f"{name} must be an object")
    return value


def _timestamp(value: Any, name: str) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise TransferError(f"{name} must be an ISO timestamp")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise TransferError(f"invalid {name}") from exc


def _required_timestamp(value: Any, name: str) -> datetime:
    parsed = _timestamp(value, name)
    if parsed is None:
        raise TransferError(f"{name} is required")
    return parsed


def _strict_bool(value: Any, name: str, default: bool = False) -> bool:
    if value is None and default is not None:
        return default
    if isinstance(value, int) and not isinstance(value, bool) and value in (0, 1):
        return bool(value)
    if not isinstance(value, bool):
        raise TransferError(f"{name} must be boolean")
    return value


def _options(value: Any, name: str) -> tuple[PollOption, ...]:
    if not isinstance(value, list):
        raise TransferError(f"{name} must be a list")
    try:
        return tuple(PollOption(item if isinstance(item, str) else _object(item, "option")["label"]) for item in value)
    except (KeyError, TypeError, ValueError) as exc:
        raise TransferError(f"invalid {name}") from exc


def _parse_poll(raw: Any) -> tuple[Poll, list[Vote]]:
    data = _object(raw, "poll")
    try:
        options = _options(data["options"], "poll options")
        poll = Poll(
            poll_id=data["poll_id"], group_id=data["group_id"], creator_id=data["creator_id"],
            question=data["question"], options=options, anonymous=_strict_bool(data.get("anonymous", False), "anonymous"),
            status=PollStatus(data.get("status", "open")), created_at=_required_timestamp(data["created_at"], "created_at"),
            deadline=_timestamp(data.get("deadline"), "deadline"), closed_at=_timestamp(data.get("closed_at"), "closed_at"),
            schedule_id=data.get("schedule_id"),
        )
        raw_votes = data.get("votes", [])
        if not isinstance(raw_votes, list):
            raise TransferError("votes must be a list")
        votes = []
        voter_ids: set[str] = set()
        for item in (_object(vote, "vote") for vote in raw_votes):
            option_index = item.get("option_index")
            if not isinstance(option_index, int) or isinstance(option_index, bool):
                raise TransferError("vote option_index must be an integer")
            vote = Vote(
                poll.poll_id, item.get("group_id", poll.group_id), item["voter_id"], option_index,
                _required_timestamp(item["created_at"], "vote created_at"),
            )
            if vote.voter_id in voter_ids:
                raise TransferError("duplicate voter in poll")
            voter_ids.add(vote.voter_id)
            votes.append(vote)
        for vote in votes:
            if vote.group_id != poll.group_id or vote.option_index >= len(poll.options):
                raise TransferError("vote does not belong to poll")
        return poll, votes
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, TransferError):
            raise
        raise TransferError("invalid poll record") from exc


def _parse_schedule(raw: Any) -> Schedule:
    data = _object(raw, "schedule")
    try:
        schedule = Schedule(
            schedule_id=data["schedule_id"], group_id=data["group_id"], creator_id=data["creator_id"],
            question=data["question"], options=_options(data["options"], "schedule options"),
            recurrence=Recurrence(data["recurrence"]), local_time=data["local_time"],
            timezone_name=data["timezone_name"], next_run=_required_timestamp(data["next_run"], "next_run"),
            active=_strict_bool(data.get("active", True), "active", True),
        )
        parse_timezone(schedule.timezone_name)
        return schedule
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, TransferError):
            raise
        raise TransferError("invalid schedule record") from exc


def validate_document(document: Any) -> tuple[list[tuple[Poll, list[Vote]]], list[Schedule]]:
    data = _object(document, "document")
    version = data.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version not in (1, SCHEMA_VERSION):
        raise TransferError("unsupported schema version")
    raw_polls = data.get("polls", [])
    raw_schedules = data.get("schedules", [])
    if not isinstance(raw_polls, list) or not isinstance(raw_schedules, list):
        raise TransferError("polls and schedules must be lists")
    if len(raw_polls) > 10000 or len(raw_schedules) > 10000:
        raise TransferError("document contains too many records")
    polls = [_parse_poll(item) for item in raw_polls]
    schedules = [_parse_schedule(item) for item in raw_schedules]
    poll_ids = [item[0].poll_id for item in polls]
    schedule_ids = [item.schedule_id for item in schedules]
    if len(poll_ids) != len(set(poll_ids)) or len(schedule_ids) != len(set(schedule_ids)):
        raise TransferError("duplicate ids in document")
    return polls, schedules


def export_json(store: SQLiteStore, group_id: str | None = None, creator_id: str | None = None) -> str:
    snapshot = store.snapshot()
    if group_id is not None:
        snapshot["polls"] = [item for item in snapshot["polls"] if item["group_id"] == group_id]
        snapshot["schedules"] = [item for item in snapshot["schedules"] if item["group_id"] == group_id]
    if creator_id is not None:
        snapshot["polls"] = [item for item in snapshot["polls"] if item["creator_id"] == creator_id]
        snapshot["schedules"] = [item for item in snapshot["schedules"] if item["creator_id"] == creator_id]
    return json.dumps(snapshot, ensure_ascii=False, sort_keys=True, indent=2)


def import_document(store: SQLiteStore, document: Any, actor: Actor) -> tuple[int, int]:
    polls, schedules = validate_document(document)
    for poll, votes in polls:
        if poll.group_id != actor.group_id and not actor.is_moderator:
            raise TransferError("import contains another group")
        if not actor.is_moderator and poll.creator_id != actor.user_id:
            raise TransferError("only creators or moderators can import records")
        for vote in votes:
            if vote.group_id != poll.group_id:
                raise TransferError("vote group mismatch")
    for schedule in schedules:
        if schedule.group_id != actor.group_id and not actor.is_moderator:
            raise TransferError("import contains another group")
        if not actor.is_moderator and schedule.creator_id != actor.user_id:
            raise TransferError("only creators or moderators can import records")
    # Validate everything before touching the database, then write in one transaction.
    with store.transaction() as conn:
        for poll, votes in polls:
            conn.execute(
                "INSERT INTO polls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (poll.poll_id, poll.group_id, poll.creator_id, poll.question, int(poll.anonymous), poll.status.value,
                 poll.created_at.isoformat(), poll.deadline.isoformat() if poll.deadline else None,
                 poll.closed_at.isoformat() if poll.closed_at else None, poll.schedule_id),
            )
            conn.executemany(
                "INSERT INTO poll_options VALUES (?, ?, ?)",
                [(poll.poll_id, index, option.label) for index, option in enumerate(poll.options)],
            )
            conn.executemany(
                "INSERT INTO votes VALUES (?, ?, ?, ?, ?)",
                [(vote.poll_id, vote.group_id, vote.voter_id, vote.option_index, vote.created_at.isoformat()) for vote in votes],
            )
        for schedule in schedules:
            conn.execute(
                "INSERT INTO schedules VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (schedule.schedule_id, schedule.group_id, schedule.creator_id, schedule.question, schedule.recurrence.value,
                 schedule.local_time, schedule.timezone_name, schedule.next_run.isoformat(), int(schedule.active)),
            )
            conn.executemany(
                "INSERT INTO schedule_options VALUES (?, ?, ?)",
                [(schedule.schedule_id, index, option.label) for index, option in enumerate(schedule.options)],
            )
    return len(polls), len(schedules)


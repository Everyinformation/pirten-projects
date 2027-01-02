"""Validated domain models for Group Pulse."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import re
from typing import Any


MAX_ID = 128
MAX_TEXT = 500
MAX_OPTIONS = 20
ID_PATTERN = re.compile(r"^[A-Za-z0-9_.:@-]{1,128}$")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value.astimezone(timezone.utc)


def validate_id(value: str, field_name: str = "id") -> str:
    if not isinstance(value, str) or not ID_PATTERN.fullmatch(value):
        raise ValueError(f"invalid {field_name}")
    return value


def validate_text(value: str, field_name: str, maximum: int = MAX_TEXT) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text")
    value = " ".join(value.strip().split())
    if not value or len(value) > maximum:
        raise ValueError(f"{field_name} must contain 1-{maximum} characters")
    return value


class PollStatus(str, Enum):
    OPEN = "open"
    CLOSED = "closed"
    EXPIRED = "expired"


class Recurrence(str, Enum):
    DAILY = "daily"
    WEEKLY = "weekly"


@dataclass(frozen=True)
class Actor:
    user_id: str
    group_id: str
    display_name: str = ""
    is_moderator: bool = False

    def __post_init__(self) -> None:
        validate_id(self.user_id, "user_id")
        validate_id(self.group_id, "group_id")
        if self.display_name and len(self.display_name) > 120:
            raise ValueError("display_name is too long")


@dataclass(frozen=True)
class PollOption:
    label: str

    def __post_init__(self) -> None:
        validate_text(self.label, "option", 200)


@dataclass(frozen=True)
class Poll:
    poll_id: str
    group_id: str
    creator_id: str
    question: str
    options: tuple[PollOption, ...]
    anonymous: bool = False
    status: PollStatus = PollStatus.OPEN
    created_at: datetime = field(default_factory=utc_now)
    deadline: datetime | None = None
    closed_at: datetime | None = None
    schedule_id: str | None = None

    def __post_init__(self) -> None:
        validate_id(self.poll_id, "poll_id")
        validate_id(self.group_id, "group_id")
        validate_id(self.creator_id, "creator_id")
        validate_text(self.question, "question")
        if not 2 <= len(self.options) <= MAX_OPTIONS:
            raise ValueError(f"poll must have 2-{MAX_OPTIONS} options")
        labels = [option.label.casefold() for option in self.options]
        if len(labels) != len(set(labels)):
            raise ValueError("poll options must be unique")
        object.__setattr__(self, "created_at", normalize_datetime(self.created_at))
        if self.deadline is not None:
            object.__setattr__(self, "deadline", normalize_datetime(self.deadline))
            if self.deadline <= self.created_at:
                raise ValueError("deadline must be after creation")
        if self.closed_at is not None:
            object.__setattr__(self, "closed_at", normalize_datetime(self.closed_at))
        if self.schedule_id is not None:
            validate_id(self.schedule_id, "schedule_id")


@dataclass(frozen=True)
class Vote:
    poll_id: str
    group_id: str
    voter_id: str
    option_index: int
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        validate_id(self.poll_id, "poll_id")
        validate_id(self.group_id, "group_id")
        validate_id(self.voter_id, "voter_id")
        if not isinstance(self.option_index, int) or isinstance(self.option_index, bool) or self.option_index < 0:
            raise ValueError("option_index must be a non-negative integer")
        object.__setattr__(self, "created_at", normalize_datetime(self.created_at))


@dataclass(frozen=True)
class Schedule:
    schedule_id: str
    group_id: str
    creator_id: str
    question: str
    options: tuple[PollOption, ...]
    recurrence: Recurrence
    local_time: str
    timezone_name: str
    next_run: datetime
    active: bool = True

    def __post_init__(self) -> None:
        validate_id(self.schedule_id, "schedule_id")
        validate_id(self.group_id, "group_id")
        validate_id(self.creator_id, "creator_id")
        validate_text(self.question, "question")
        if not 2 <= len(self.options) <= MAX_OPTIONS:
            raise ValueError(f"schedule must have 2-{MAX_OPTIONS} options")
        if len({option.label.casefold() for option in self.options}) != len(self.options):
            raise ValueError("schedule options must be unique")
        if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", self.local_time):
            raise ValueError("local_time must use HH:MM")
        if not isinstance(self.timezone_name, str) or len(self.timezone_name) > 100 or (self.timezone_name != "UTC" and "/" not in self.timezone_name):
            raise ValueError("timezone_name must be an IANA timezone")
        object.__setattr__(self, "next_run", normalize_datetime(self.next_run))


def model_to_dict(model: Any) -> dict[str, Any]:
    """Small explicit serializer used by transfer and tests."""
    if isinstance(model, PollOption):
        return {"label": model.label}
    if isinstance(model, Poll):
        return {
            "poll_id": model.poll_id,
            "group_id": model.group_id,
            "creator_id": model.creator_id,
            "question": model.question,
            "options": [model_to_dict(option) for option in model.options],
            "anonymous": model.anonymous,
            "status": model.status.value,
            "created_at": model.created_at.isoformat(),
            "deadline": model.deadline.isoformat() if model.deadline else None,
            "closed_at": model.closed_at.isoformat() if model.closed_at else None,
            "schedule_id": model.schedule_id,
        }
    if isinstance(model, Vote):
        return {
            "poll_id": model.poll_id,
            "group_id": model.group_id,
            "voter_id": model.voter_id,
            "option_index": model.option_index,
            "created_at": model.created_at.isoformat(),
        }
    if isinstance(model, Schedule):
        return {
            "schedule_id": model.schedule_id,
            "group_id": model.group_id,
            "creator_id": model.creator_id,
            "question": model.question,
            "options": [model_to_dict(option) for option in model.options],
            "recurrence": model.recurrence.value,
            "local_time": model.local_time,
            "timezone_name": model.timezone_name,
            "next_run": model.next_run.isoformat(),
            "active": model.active,
        }
    raise TypeError(f"unsupported model {type(model)!r}")


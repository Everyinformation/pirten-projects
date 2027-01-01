"""Validated, dependency-free domain models for Task Lantern."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
import re
from typing import Iterable, Optional


class ValidationError(ValueError):
    """Raised when untrusted input cannot become a valid domain value."""


class TaskStatus(str, Enum):
    OPEN = "open"
    DONE = "done"


_ID_RE = re.compile(r"^[^\x00\r\n]{1,160}$")


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso_utc(value: datetime) -> str:
    """Return a canonical UTC ISO-8601 string with a trailing ``Z``."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValidationError("datetime must include a timezone")
    return value.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def parse_iso_utc(value: Optional[str]) -> Optional[datetime]:
    if value is None or value == "":
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError("invalid ISO datetime") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValidationError("datetime must include a timezone")
    return parsed.astimezone(timezone.utc).replace(microsecond=0)


def validate_identifier(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not _ID_RE.fullmatch(value.strip()):
        raise ValidationError(f"invalid {field_name}")
    return value.strip()


def validate_bounded_text(value: str, field_name: str, maximum: int, *, required: bool = False) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be text")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValidationError(f"{field_name} is required")
    if len(cleaned) > maximum:
        raise ValidationError(f"{field_name} is too long (maximum {maximum})")
    if "\x00" in cleaned:
        raise ValidationError(f"{field_name} contains an invalid character")
    return cleaned


def normalize_tags(tags: Iterable[str] | None) -> tuple[str, ...]:
    if tags is None:
        return ()
    result: list[str] = []
    for raw in tags:
        tag = validate_bounded_text(raw, "tag", 40, required=True).lower()
        if any(char.isspace() for char in tag):
            raise ValidationError("tags cannot contain whitespace")
        if tag not in result:
            result.append(tag)
    if len(result) > 20:
        raise ValidationError("too many tags (maximum 20)")
    return tuple(result)


@dataclass(frozen=True)
class Workspace:
    id: Optional[int]
    chat_id: str
    locale: str = "en"
    timezone_name: str = "UTC"
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        if self.id is not None and (not isinstance(self.id, int) or self.id <= 0):
            raise ValidationError("workspace id must be positive")
        validate_identifier(self.chat_id, "chat id")
        if self.locale not in {"en", "zh"}:
            raise ValidationError("locale must be en or zh")
        validate_bounded_text(self.timezone_name, "timezone", 64, required=True)


@dataclass(frozen=True)
class Task:
    id: Optional[int]
    workspace_id: int
    title: str
    details: str = ""
    assignee: Optional[str] = None
    creator: str = ""
    tags: tuple[str, ...] = ()
    due_at: Optional[datetime] = None
    status: TaskStatus = TaskStatus.OPEN
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)
    completed_at: Optional[datetime] = None

    def __post_init__(self) -> None:
        if self.id is not None and (not isinstance(self.id, int) or self.id <= 0):
            raise ValidationError("task id must be positive")
        if not isinstance(self.workspace_id, int) or self.workspace_id <= 0:
            raise ValidationError("workspace id must be positive")
        validate_bounded_text(self.title, "title", 200, required=True)
        validate_bounded_text(self.details, "details", 4000)
        validate_identifier(self.creator, "creator")
        if self.assignee is not None:
            validate_identifier(self.assignee, "assignee")
        object.__setattr__(self, "tags", normalize_tags(self.tags))
        if not isinstance(self.status, TaskStatus):
            try:
                object.__setattr__(self, "status", TaskStatus(self.status))
            except ValueError as exc:
                raise ValidationError("invalid task status") from exc
        if self.due_at is not None and (self.due_at.tzinfo is None or self.due_at.utcoffset() is None):
            raise ValidationError("due datetime must include a timezone")
        if self.completed_at is not None and (self.completed_at.tzinfo is None or self.completed_at.utcoffset() is None):
            raise ValidationError("completion datetime must include a timezone")
        if self.status is TaskStatus.DONE and self.completed_at is None:
            raise ValidationError("done task must have completed_at")
        if self.status is TaskStatus.OPEN and self.completed_at is not None:
            raise ValidationError("open task cannot have completed_at")

    @property
    def is_done(self) -> bool:
        return self.status is TaskStatus.DONE

    def with_status(self, status: TaskStatus, changed_at: Optional[datetime] = None) -> "Task":
        changed_at = changed_at or utc_now()
        if status is TaskStatus.DONE:
            return Task(**{**self.__dict__, "status": status, "completed_at": changed_at, "updated_at": changed_at})
        return Task(**{**self.__dict__, "status": status, "completed_at": None, "updated_at": changed_at})

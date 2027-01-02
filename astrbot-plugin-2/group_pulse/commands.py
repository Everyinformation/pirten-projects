"""Pure command parsing and a thin command processor."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import shlex
import sqlite3
import threading
import time
from pathlib import Path
import re
from typing import Callable

from .i18n import message
from .models import Actor, PollStatus, Recurrence
from .service import NotFound, PermissionDenied, PollService, ServiceError
from .transfer import TransferError, import_document


@dataclass(frozen=True)
class ParsedCommand:
    action: str
    parts: tuple[str, ...] = ()
    flags: tuple[tuple[str, str | bool], ...] = ()

    def flag(self, name: str, default=None):
        for key, value in self.flags:
            if key == name:
                return value
        return default


def _flags(tokens: list[str]) -> tuple[list[str], tuple[tuple[str, str | bool], ...]]:
    parts: list[str] = []
    flags: list[tuple[str, str | bool]] = []
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if not token.startswith("--"):
            parts.append(token)
            index += 1
            continue
        key = token[2:]
        if not key or any(char not in "abcdefghijklmnopqrstuvwxyz0123456789-_" for char in key):
            raise ValueError("invalid flag")
        if index + 1 < len(tokens) and not tokens[index + 1].startswith("--"):
            flags.append((key, tokens[index + 1]))
            index += 2
        else:
            flags.append((key, True))
            index += 1
    return parts, tuple(flags)


def parse_command(text: str) -> ParsedCommand:
    if not isinstance(text, str) or len(text) > 2000 or any(ord(char) < 32 and char not in "\t" for char in text):
        raise ValueError("invalid command")
    try:
        tokens = shlex.split(text.strip())
    except ValueError as exc:
        raise ValueError("invalid quoting") from exc
    if len(tokens) < 2 or tokens[0] != "/poll":
        raise ValueError("command must start with /poll")
    action = tokens[1].lower()
    raw = tokens[2:]
    if action in {"create", "schedule"}:
        # Remove flags while preserving every pipe separator, then split into
        # a question and any number of option segments.
        non_flag: list[str] = []
        flag_tokens: list[str] = []
        index = 0
        while index < len(raw):
            if raw[index].startswith("--"):
                flag_tokens.append(raw[index])
                if index + 1 < len(raw) and not raw[index + 1].startswith("--"):
                    flag_tokens.append(raw[index + 1])
                    index += 2
                else:
                    index += 1
            else:
                non_flag.append(raw[index])
                index += 1
        segments: list[list[str]] = [[]]
        for token in non_flag:
            if token == "|":
                segments.append([])
            else:
                segments[-1].append(token)
        if len(segments) < 3:
            raise ValueError("at least two options are required")
        parts = [" ".join(segment).strip() for segment in segments]
        if any(not part for part in parts):
            raise ValueError("question and options cannot be empty")
        _, flags = _flags(flag_tokens)
        return ParsedCommand(action, tuple(parts), flags)
    parts, flags = _flags(raw)
    return ParsedCommand(action, tuple(parts), flags)


class RateLimiter:
    def __init__(self, limit: int = 10, window_seconds: float = 60.0, clock: Callable[[], float] = time.monotonic) -> None:
        if limit < 1 or window_seconds <= 0:
            raise ValueError("invalid rate limiter settings")
        self.limit, self.window_seconds, self.clock = limit, window_seconds, clock
        self._events: dict[tuple[str, str], list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, actor: Actor) -> bool:
        with self._lock:
            key = (actor.group_id, actor.user_id)
            now = self.clock()
            events = [stamp for stamp in self._events.get(key, []) if now - stamp < self.window_seconds]
            if len(events) >= self.limit:
                self._events[key] = events
                return False
            events.append(now)
            self._events[key] = events
            return True


class CommandProcessor:
    def __init__(self, service: PollService, limiter: RateLimiter | None = None, language: str = "en") -> None:
        self.service, self.limiter, self.language = service, limiter or RateLimiter(), language

    def handle(self, actor: Actor, text: str) -> str:
        if not self.limiter.allow(actor):
            return message("error", self.language, message="rate limit exceeded")
        try:
            command = parse_command(text)
            return self._dispatch(actor, command)
        except (NotFound, PermissionDenied) as exc:
            return message("denied" if isinstance(exc, PermissionDenied) else "not_found", self.language)
        except (ServiceError, TransferError, ValueError, OSError, sqlite3.Error) as exc:
            return message("error", self.language, message=str(exc))

    def _dispatch(self, actor: Actor, command: ParsedCommand) -> str:
        p, flag = command.parts, command.flag
        if command.action == "help":
            return message("help", self.language)
        if command.action == "create":
            deadline = flag("minutes")
            if isinstance(deadline, bool):
                raise ValueError("minutes requires a number")
            poll = self.service.create_poll(actor, p[0], list(p[1:]), int(deadline) if deadline is not None else None, bool(flag("anonymous", False)))
            return message("created", self.language, id=poll.poll_id, question=poll.question)
        if command.action == "vote":
            if len(p) != 2:
                raise ValueError("usage: vote POLL_ID OPTION_NUMBER")
            self.service.vote(actor, p[0], int(p[1]) - 1)
            return message("voted", self.language, id=p[0])
        if command.action == "results":
            if len(p) != 1:
                raise ValueError("usage: results POLL_ID")
            poll, counts, votes = self.service.results(actor, p[0])
            lines = "\n".join(f"{index + 1}. {option.label}: {counts.get(index, 0)}" for index, option in enumerate(poll.options))
            return message("results", self.language, question=poll.question, lines=lines)
        if command.action == "close":
            if len(p) != 1:
                raise ValueError("usage: close POLL_ID")
            poll = self.service.close(actor, p[0])
            return message("closed", self.language, id=poll.poll_id)
        if command.action == "list":
            if len(p) > 1:
                raise ValueError("usage: list [open|closed|expired]")
            status = PollStatus(p[0]) if p else None
            polls = self.service.list(actor, status)
            lines = "\n".join(f"{poll.poll_id} [{poll.status.value}] {poll.question}" for poll in polls) or "(none)"
            return message("listed", self.language, lines=lines)
        if command.action == "schedule":
            if len(p) < 2:
                raise ValueError("usage: schedule question | option | option --every daily --at HH:MM --tz Area/City")
            recurrence = Recurrence(str(flag("every", "daily")).lower())
            at = flag("at")
            if at is None or isinstance(at, bool):
                raise ValueError("--at HH:MM is required")
            schedule = self.service.create_schedule(actor, p[0], list(p[1:]), recurrence, str(at), str(flag("tz", "UTC")))
            return message("scheduled", self.language, id=schedule.schedule_id, time=schedule.next_run.isoformat())
        if command.action == "schedules":
            schedules = self.service.list_schedules(actor)
            lines = "\n".join(f"{item.schedule_id} [{item.recurrence.value}] {item.question}" for item in schedules) or "(none)"
            return message("listed", self.language, lines=lines)
        if command.action == "cancel-schedule":
            if len(p) != 1:
                raise ValueError("usage: cancel-schedule SCHEDULE_ID")
            self.service.cancel_schedule(actor, p[0])
            return message("cancelled", self.language, id=p[0])
        if command.action == "import":
            import json
            if len(p) != 1:
                raise ValueError("usage: import FILE")
            path = self._safe_path(p[0])
            with path.open("r", encoding="utf-8") as handle:
                count = import_document(self.service.store, json.load(handle), actor)
            return message("imported", self.language, polls=count[0], schedules=count[1])
        if command.action == "export":
            from .transfer import export_json
            if len(p) > 1:
                raise ValueError("usage: export [FILE]")
            path = p[0] if p else "group-pulse-export.json"
            safe_path = self._safe_path(path)
            with safe_path.open("x", encoding="utf-8") as handle:
                handle.write(export_json(self.service.store, actor.group_id, None if actor.is_moderator else actor.user_id))
            return message("exported", self.language, path=str(safe_path))
        raise ValueError("unknown command")

    @staticmethod
    def _safe_path(value: str) -> Path:
        if not value or len(value) > 240 or "\x00" in value:
            raise ValueError("unsafe path")
        normalized = value.replace("\\", "/")
        if normalized.startswith("/") or normalized.startswith("~") or re.match(r"^[A-Za-z]:", normalized):
            raise ValueError("unsafe path")
        if ".." in normalized.split("/"):
            raise ValueError("unsafe path")
        return Path(normalized)


"""Pure command parsing, role checks, and in-memory rate limiting."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from enum import Enum
import shlex
import threading
import time
from typing import Optional

from .models import ValidationError


class CommandError(ValueError):
    """Raised when a command cannot be parsed safely."""


class CommandName(str, Enum):
    ADD = "add"
    LIST = "list"
    SHOW = "show"
    DONE = "done"
    REOPEN = "reopen"
    DELETE = "delete"
    STATS = "stats"
    EXPORT = "export"
    IMPORT = "import"
    SETTINGS = "settings"
    HELP = "help"


@dataclass(frozen=True)
class ParsedCommand:
    name: CommandName
    args: tuple[str, ...] = ()
    options: tuple[tuple[str, str], ...] = ()
    details: str = ""

    def option(self, name: str, default: Optional[str] = None) -> Optional[str]:
        for key, value in self.options:
            if key == name:
                return value
        return default


class Role(str, Enum):
    MEMBER = "member"
    ADMIN = "admin"


def _parse_positive_id(value: str) -> str:
    try:
        number = int(value)
    except ValueError as exc:
        raise CommandError("task id must be a positive integer") from exc
    if number <= 0:
        raise CommandError("task id must be a positive integer")
    return str(number)


def _options(tokens: list[str], allowed: set[str]) -> tuple[list[str], list[tuple[str, str]]]:
    positional: list[str] = []
    options: list[tuple[str, str]] = []
    for token in tokens:
        if "=" in token and token.split("=", 1)[0] in allowed:
            key, value = token.split("=", 1)
            if not value:
                raise CommandError(f"{key} cannot be empty")
            options.append((key, value))
        else:
            positional.append(token)
    return positional, options


def parse_command(text: str, prefix: str = "/task") -> Optional[ParsedCommand]:
    if not isinstance(text, str) or not isinstance(prefix, str) or not prefix:
        raise CommandError("invalid command text")
    if len(text) > 4000:
        raise CommandError("command is too long")
    stripped = text.strip()
    if not stripped.startswith(prefix):
        return None
    remainder = stripped[len(prefix):].strip()
    if not remainder:
        return ParsedCommand(CommandName.HELP)
    try:
        tokens = shlex.split(remainder, comments=False, posix=True)
    except ValueError as exc:
        raise CommandError("unbalanced quotes") from exc
    if len(tokens) > 80:
        raise CommandError("too many command arguments")
    name_text = tokens.pop(0).lower()
    try:
        name = CommandName(name_text)
    except ValueError as exc:
        raise CommandError("unknown subcommand") from exc
    if name is CommandName.HELP:
        if tokens:
            raise CommandError("help takes no arguments")
        return ParsedCommand(name)
    if name is CommandName.ADD:
        details = ""
        if "--" in tokens:
            divider = tokens.index("--")
            detail_tokens = tokens[divider + 1:]
            details = " ".join(detail_tokens)
            tokens = tokens[:divider]
        positional, options = _options(tokens, {"due", "for", "tags"})
        if not positional:
            raise CommandError("add requires a title")
        if len(positional) != 1:
            raise CommandError("quote a multi-word title")
        if len(details) > 4000:
            raise CommandError("details are too long")
        return ParsedCommand(name, (positional[0],), tuple(options), details)
    if name is CommandName.LIST:
        status: Optional[str] = None
        mine = False
        query: list[str] = []
        for token in tokens:
            lowered = token.lower()
            if lowered in {"all", "open", "done", "overdue"}:
                if status is not None:
                    raise CommandError("choose only one list status")
                status = lowered
            elif lowered == "mine":
                mine = True
            else:
                query.append(token)
        options = (("status", status or "open"), ("mine", "1" if mine else "0"))
        return ParsedCommand(name, tuple(query), options)
    if name in {CommandName.SHOW, CommandName.DONE, CommandName.REOPEN, CommandName.DELETE}:
        if len(tokens) != 1:
            raise CommandError(f"{name.value} requires one task id")
        return ParsedCommand(name, (_parse_positive_id(tokens[0]),))
    if name is CommandName.STATS:
        if tokens:
            raise CommandError("stats takes no arguments")
        return ParsedCommand(name)
    if name is CommandName.EXPORT:
        if len(tokens) > 1:
            raise CommandError("export accepts at most one path")
        return ParsedCommand(name, tuple(tokens))
    if name is CommandName.IMPORT:
        if not tokens or len(tokens) > 2 or (len(tokens) == 2 and tokens[1].lower() != "replace"):
            raise CommandError("import requires a path and optional replace")
        options = (("replace", "1"),) if len(tokens) == 2 else ()
        return ParsedCommand(name, (tokens[0],), options)
    if name is CommandName.SETTINGS:
        positional, options = _options(tokens, {"locale", "timezone"})
        if positional or not options:
            raise CommandError("settings requires locale= or timezone=")
        seen: set[str] = set()
        for key, _ in options:
            if key in seen:
                raise CommandError(f"duplicate setting: {key}")
            seen.add(key)
        return ParsedCommand(name, (), tuple(options))
    raise CommandError("unsupported command")


def authorize(command: ParsedCommand, role: Role, *, allow_member_delete: bool = False) -> None:
    if role is Role.ADMIN:
        return
    if command.name in {CommandName.IMPORT, CommandName.SETTINGS}:
        raise PermissionError("administrator role required")
    if command.name is CommandName.DELETE and not allow_member_delete:
        raise PermissionError("administrator role required")


class RateLimitExceeded(RuntimeError):
    def __init__(self, retry_after: float):
        super().__init__("rate limit exceeded")
        self.retry_after = max(0.0, retry_after)


class RateLimiter:
    def __init__(self, max_events: int = 20, window_seconds: float = 60.0, clock=time.monotonic):
        if max_events <= 0 or window_seconds <= 0:
            raise ValidationError("rate limit values must be positive")
        self.max_events = int(max_events)
        self.window_seconds = float(window_seconds)
        self.clock = clock
        self._events: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        if not isinstance(key, str) or not key or len(key) > 320:
            raise ValidationError("invalid rate-limit key")
        now = self.clock()
        with self._lock:
            events = self._events.setdefault(key, deque())
            cutoff = now - self.window_seconds
            while events and events[0] <= cutoff:
                events.popleft()
            if len(events) >= self.max_events:
                raise RateLimitExceeded(events[0] + self.window_seconds - now)
            events.append(now)

    def clear(self, key: Optional[str] = None) -> None:
        with self._lock:
            if key is None:
                self._events.clear()
            else:
                self._events.pop(key, None)

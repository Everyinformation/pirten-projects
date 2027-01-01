"""Optional AstrBot adapter for the Task Lantern core.

The module deliberately remains importable in a plain Python environment. This
makes local tests, the CLI, and packaging checks independent of AstrBot.
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from task_lantern.commands import (
    CommandError,
    CommandName,
    ParsedCommand,
    RateLimitExceeded,
    RateLimiter,
    Role,
    authorize,
    parse_command,
)
from task_lantern.models import TaskStatus, ValidationError
from task_lantern.i18n import Translator, format_error, format_stats, format_task, format_task_list
from task_lantern.scheduling import get_timezone
from task_lantern.service import PermissionDenied, ServiceError, TaskService
from task_lantern.storage import SQLiteStorage, StorageError

try:  # pragma: no cover - exercised by optional host integration
    from astrbot.api.event import AstrMessageEvent, filter
    from astrbot.api.star import Context, Star, register
    ASTRBOT_AVAILABLE = True
except ImportError:  # pragma: no cover - normal local test path
    ASTRBOT_AVAILABLE = False
    AstrMessageEvent = Any
    Context = Any

    class Star:
        def __init__(self, context: Any = None, config: Any = None):
            self.context = context
            self.config = config or {}

    def register(*_args: Any, **_kwargs: Any):
        def decorator(cls: type) -> type:
            return cls
        return decorator

    class _Filter:
        @staticmethod
        def command(*_args: Any, **_kwargs: Any):
            def decorator(func: Any) -> Any:
                return func
            return decorator

    filter = _Filter()


@register("task_lantern", "Task Lantern", "Shared chat tasks and due reminders", "1.0.0")
class TaskLanternPlugin(Star):
    """AstrBot plugin entry point with a framework-neutral command method."""

    def __init__(self, context: Context = None, config: Any = None):
        try:
            super().__init__(context, config)
        except TypeError:
            super().__init__(context)
        source = config if config is not None else getattr(self, "config", {})
        if source is None:
            source = {}
        if not isinstance(source, Mapping):
            raise ValidationError("plugin config must be an object")
        raw = dict(source)
        self.config = raw
        database_text = self._config_text(raw, "database_path", "data/task_lantern.sqlite3", 512)
        backup_text = self._config_text(raw, "backup_dir", "data/backups", 512)
        database_path = Path(database_text)
        backup_dir = Path(backup_text)
        self.backup_dir = backup_dir
        self.prefix = self._config_text(raw, "command_prefix", "/task", 40)
        if any(char.isspace() for char in self.prefix):
            raise ValidationError("command prefix cannot contain whitespace")
        self.allow_member_delete = self._config_bool(raw, "allow_member_delete", False)
        rate_count = self._config_int(raw, "rate_limit_count", 20, minimum=1)
        rate_window = self._config_number(raw, "rate_limit_window_seconds", 60.0, minimum=0.001)
        self.poll_interval_seconds = self._config_int(raw, "poll_interval_seconds", 30, minimum=5)
        default_locale = self._config_text(raw, "default_locale", "en", 2)
        if default_locale not in {"en", "zh"}:
            raise ValidationError("invalid default_locale")
        default_timezone = self._config_text(raw, "default_timezone", "UTC", 64)
        get_timezone(default_timezone)
        self.storage = SQLiteStorage(database_path)
        self.service = TaskService(
            self.storage,
            default_locale=default_locale,
            default_timezone=default_timezone,
            allow_member_delete=self.allow_member_delete,
        )
        self.rate_limiter = RateLimiter(
            rate_count, rate_window
        )

    @staticmethod
    def _config_text(values: Mapping[str, Any], key: str, default: str, maximum: int) -> str:
        value = values.get(key, default)
        if not isinstance(value, str) or not value.strip() or len(value) > maximum or "\x00" in value:
            raise ValidationError(f"invalid {key}")
        return value.strip()

    @staticmethod
    def _config_bool(values: Mapping[str, Any], key: str, default: bool) -> bool:
        value = values.get(key, default)
        if not isinstance(value, bool):
            raise ValidationError(f"invalid {key}")
        return value

    @staticmethod
    def _config_int(values: Mapping[str, Any], key: str, default: int, *, minimum: int) -> int:
        value = values.get(key, default)
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValidationError(f"invalid {key}")
        return value

    @staticmethod
    def _config_number(values: Mapping[str, Any], key: str, default: float, *, minimum: float) -> float:
        value = values.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < minimum:
            raise ValidationError(f"invalid {key}")
        return float(value)

    def close(self) -> None:
        self.storage.close()

    def handle_text(self, chat_id: str, user_id: str, text: str, *, role: Role = Role.MEMBER) -> str:
        try:
            parsed = parse_command(text, self.prefix)
            if parsed is None:
                return ""
            self.rate_limiter.check(f"{chat_id}:{user_id}")
            authorize(parsed, role, allow_member_delete=self.allow_member_delete)
            return self._dispatch(chat_id, user_id, parsed, role)
        except (CommandError, PermissionError, RateLimitExceeded, ValidationError, ServiceError, StorageError, ValueError) as exc:
            try:
                locale = self.service.workspace(chat_id).locale
            except Exception:
                locale = "en"
            return format_error(exc, Translator(locale))

    def _dispatch(self, chat_id: str, user_id: str, command: ParsedCommand, role: Role) -> str:
        workspace = self.service.workspace(chat_id)
        translator = Translator(workspace.locale)
        if command.name is CommandName.HELP:
            return translator.text("help")
        if command.name is CommandName.ADD:
            due = command.option("due")
            due_at = None
            if due:
                from task_lantern.scheduling import parse_user_datetime
                due_at = parse_user_datetime(due, workspace.timezone_name)
            task = self.service.create_task(
                chat_id, user_id, command.args[0], details=command.details,
                assignee=command.option("for"),
                tags=tuple(command.option("tags", "").split(",")) if command.option("tags") else (),
                due_at=due_at,
            )
            return translator.text("created", id=task.id, title=task.title)
        if command.name is CommandName.LIST:
            status_name = command.option("status", "open")
            status = None if status_name in {"all", "overdue"} else TaskStatus(status_name)
            from task_lantern.scheduling import utc_now
            overdue = utc_now() if status_name == "overdue" else None
            tasks = self.service.list_tasks(
                chat_id, status=status, actor=user_id, mine=command.option("mine") == "1",
                query=" ".join(command.args), overdue_before=overdue,
            )
            if not tasks:
                return translator.text("empty")
            return format_task_list(tasks, translator, workspace.timezone_name)
        if command.name is CommandName.SHOW:
            task = self.service.get_task(chat_id, int(command.args[0]))
            if task is None:
                return translator.text("task_not_found")
            due = task.due_at.isoformat() if task.due_at else "none"
            return f"{format_task(task, translator, workspace.timezone_name)}\n{task.details}".rstrip()
        if command.name is CommandName.DONE:
            task = self.service.complete_task(chat_id, user_id, int(command.args[0]))
            return translator.text("completed", id=task.id, title=task.title)
        if command.name is CommandName.REOPEN:
            task = self.service.reopen_task(chat_id, user_id, int(command.args[0]))
            return translator.text("reopened", id=task.id, title=task.title)
        if command.name is CommandName.DELETE:
            deleted = self.service.delete_task(chat_id, user_id, int(command.args[0]), is_admin=role is Role.ADMIN)
            return translator.text("deleted") if deleted else translator.text("task_not_found")
        if command.name is CommandName.STATS:
            stats = self.service.stats(chat_id)
            return format_stats(stats, translator)
        if command.name is CommandName.SETTINGS:
            locale = command.option("locale", workspace.locale)
            timezone_name = command.option("timezone", workspace.timezone_name)
            updated = self.service.update_settings(chat_id, user_id, locale=locale, timezone_name=timezone_name)
            return translator.text("settings", locale=updated.locale, timezone=updated.timezone_name)
        if command.name is CommandName.EXPORT:
            from task_lantern.transfer import export_to_file
            path = export_to_file(self.service, chat_id, self.backup_dir, command.args[0] if command.args else None)
            return translator.text("exported", name=path.name)
        if command.name is CommandName.IMPORT:
            from task_lantern.transfer import import_from_file
            count = import_from_file(
                self.service, chat_id, user_id, self.backup_dir, command.args[0],
                replace=command.option("replace") == "1",
            )
            return translator.text("imported", count=count)
        return "Unsupported command."

    @filter.command("task")
    async def task_command(self, event: AstrMessageEvent) -> str:
        """Translate a framework event into the framework-neutral handler."""
        chat_id = self._event_value(event, "get_group_id", "group_id", "private")
        user_id = self._event_value(event, "get_sender_id", "sender_id", "unknown-user")
        text = self._event_value(event, "message_str", "message", "")
        result = self.handle_text(chat_id, user_id, text)
        sender = getattr(event, "send", None)
        if sender is not None:
            maybe = sender(result)
            if asyncio.iscoroutine(maybe):
                await maybe
        return result

    @staticmethod
    def _event_value(event: Any, method_name: str, attribute_name: str, default: str) -> str:
        method = getattr(event, method_name, None)
        if callable(method):
            value = method()
        else:
            value = getattr(event, attribute_name, default)
        return str(value if value not in (None, "") else default)


__all__ = ["ASTRBOT_AVAILABLE", "TaskLanternPlugin"]

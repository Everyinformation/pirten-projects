"""Application rules for Task Lantern."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Task, TaskStatus, ValidationError, Workspace, validate_identifier, validate_bounded_text
from .scheduling import get_timezone
from .storage import SQLiteStorage, StorageError


class ServiceError(RuntimeError):
    """A user-safe service failure."""


class PermissionDenied(ServiceError):
    """The actor cannot perform the requested operation."""


class TaskService:
    def __init__(
        self,
        storage: SQLiteStorage,
        *,
        default_locale: str = "en",
        default_timezone: str = "UTC",
        allow_member_delete: bool = False,
    ):
        if default_locale not in {"en", "zh"}:
            raise ValidationError("default locale must be en or zh")
        self.storage = storage
        self.default_locale = default_locale
        self.default_timezone = validate_bounded_text(default_timezone, "timezone", 64, required=True)
        get_timezone(self.default_timezone)
        self.allow_member_delete = bool(allow_member_delete)

    def workspace(self, chat_id: str) -> Workspace:
        chat_id = validate_identifier(chat_id, "chat id")
        return self.storage.get_or_create_workspace(chat_id, self.default_locale, self.default_timezone)

    def create_task(
        self,
        chat_id: str,
        actor: str,
        title: str,
        *,
        details: str = "",
        assignee: Optional[str] = None,
        tags: tuple[str, ...] | list[str] = (),
        due_at: Optional[datetime] = None,
    ) -> Task:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        task = Task(None, workspace.id or 0, title, details, assignee, actor, tuple(tags), due_at)
        return self.storage.insert_task_with_event(task, actor, "create")

    def list_tasks(
        self,
        chat_id: str,
        *,
        status: Optional[TaskStatus] = None,
        actor: Optional[str] = None,
        mine: bool = False,
        query: Optional[str] = None,
        overdue_before: Optional[datetime] = None,
        limit: int = 100,
    ) -> list[Task]:
        workspace = self.workspace(chat_id)
        assignee = None
        if mine:
            if not actor:
                raise ValidationError("actor is required for mine")
            assignee = validate_identifier(actor, "actor")
        return self.storage.list_tasks(
            workspace.id or 0, status=status, assignee=assignee, query=query,
            overdue_before=overdue_before, limit=limit
        )

    def get_task(self, chat_id: str, task_id: int) -> Optional[Task]:
        workspace = self.workspace(chat_id)
        return self.storage.get_task(workspace.id or 0, task_id)

    def set_status(self, chat_id: str, actor: str, task_id: int, status: TaskStatus) -> Task:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        task = self.storage.get_task(workspace.id or 0, task_id)
        if task is None:
            raise ServiceError("task not found")
        updated = self.storage.set_task_status_with_event(workspace.id or 0, task_id, actor, status)
        if updated is None:
            raise ServiceError("task not found")
        return updated

    def complete_task(self, chat_id: str, actor: str, task_id: int) -> Task:
        return self.set_status(chat_id, actor, task_id, TaskStatus.DONE)

    def reopen_task(self, chat_id: str, actor: str, task_id: int) -> Task:
        return self.set_status(chat_id, actor, task_id, TaskStatus.OPEN)

    def delete_task(self, chat_id: str, actor: str, task_id: int, *, is_admin: bool = False) -> bool:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        task = self.storage.get_task(workspace.id or 0, task_id)
        if task is None:
            return False
        if not (is_admin or self.allow_member_delete or task.creator == actor):
            raise PermissionDenied("only the creator or an administrator can delete this task")
        return self.storage.delete_task_with_event(workspace.id or 0, task_id, actor)

    def update_settings(self, chat_id: str, actor: str, *, locale: str, timezone_name: str) -> Workspace:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        get_timezone(timezone_name)
        return self.storage.update_workspace_with_event(
            workspace.id or 0, locale=locale, timezone_name=timezone_name, actor=actor
        )

    def stats(self, chat_id: str) -> dict[str, int]:
        workspace = self.workspace(chat_id)
        return self.storage.task_stats(workspace.id or 0)

    def export_data(self, chat_id: str) -> dict:
        workspace = self.workspace(chat_id)
        return self.storage.export_workspace(workspace.id or 0)

    def replace_tasks(self, chat_id: str, actor: str, tasks: list[Task]) -> int:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        remapped = [
            Task(
                task.id,
                workspace.id or 0,
                task.title,
                task.details,
                task.assignee,
                task.creator,
                task.tags,
                task.due_at,
                task.status,
                task.created_at,
                task.updated_at,
                task.completed_at,
            )
            for task in tasks
        ]
        return self.storage.replace_workspace_tasks(workspace.id or 0, remapped, actor)

    def append_tasks(self, chat_id: str, actor: str, tasks: list[Task]) -> int:
        actor = validate_identifier(actor, "actor")
        workspace = self.workspace(chat_id)
        remapped = [
            Task(
                None,
                workspace.id or 0,
                task.title,
                task.details,
                task.assignee,
                task.creator,
                task.tags,
                task.due_at,
                task.status,
                task.created_at,
                task.updated_at,
                task.completed_at,
            )
            for task in tasks
        ]
        return self.storage.append_import_tasks(workspace.id or 0, remapped, actor)

"""SQLite persistence with small, explicit migrations and transactional helpers."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
import json
from pathlib import Path
import sqlite3
import threading
from typing import Any, Iterator, Optional, Sequence

from .models import (
    Task,
    TaskStatus,
    ValidationError,
    Workspace,
    iso_utc,
    parse_iso_utc,
    utc_now,
    validate_identifier,
)


class StorageError(RuntimeError):
    """Raised for persistence failures that callers can safely report."""


class SQLiteStorage:
    """Thread-safe SQLite repository.

    A storage instance owns one connection. Public methods serialize access with
    a re-entrant lock, while multi-step changes use ``transaction`` to ensure
    event records and task updates commit together.
    """

    LATEST_SCHEMA = 2

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if self.path.exists() and self.path.is_dir():
            raise StorageError("database path points to a directory")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        try:
            self._connection = sqlite3.connect(
                str(self.path), timeout=10, check_same_thread=False, isolation_level=None
            )
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA busy_timeout = 10000")
            self._migrate()
        except sqlite3.Error as exc:
            raise StorageError("could not initialize database") from exc

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                self._connection.execute("BEGIN IMMEDIATE")
                yield self._connection
                self._connection.execute("COMMIT")
            except sqlite3.Error as exc:
                try:
                    self._connection.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise StorageError("database transaction failed") from exc
            except Exception:
                try:
                    self._connection.execute("ROLLBACK")
                except sqlite3.Error:
                    pass
                raise

    def _migrate(self) -> None:
        with self._lock:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_meta (version INTEGER NOT NULL)"
            )
            row = self._connection.execute("SELECT version FROM schema_meta LIMIT 1").fetchone()
            version = int(row[0]) if row else 0
            if version < 1:
                self._connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS workspaces (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        chat_id TEXT NOT NULL UNIQUE,
                        locale TEXT NOT NULL DEFAULT 'en',
                        timezone TEXT NOT NULL DEFAULT 'UTC',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    );
                    CREATE TABLE IF NOT EXISTS tasks (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                        title TEXT NOT NULL,
                        details TEXT NOT NULL DEFAULT '',
                        assignee TEXT,
                        creator TEXT NOT NULL,
                        tags_json TEXT NOT NULL DEFAULT '[]',
                        due_at TEXT,
                        status TEXT NOT NULL CHECK(status IN ('open', 'done')),
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        completed_at TEXT
                    );
                    CREATE TABLE IF NOT EXISTS events (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        workspace_id INTEGER NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
                        task_id INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
                        actor TEXT NOT NULL,
                        action TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_tasks_workspace_status ON tasks(workspace_id, status);
                    CREATE INDEX IF NOT EXISTS idx_tasks_due ON tasks(workspace_id, due_at);
                    CREATE INDEX IF NOT EXISTS idx_events_workspace ON events(workspace_id, created_at);
                    """
                )
                self._connection.execute("DELETE FROM schema_meta")
                self._connection.execute("INSERT INTO schema_meta(version) VALUES (1)")
                version = 1
            if version < 2:
                self._connection.execute(
                    "CREATE INDEX IF NOT EXISTS idx_tasks_assignee ON tasks(workspace_id, assignee)"
                )
                self._connection.execute("UPDATE schema_meta SET version = 2")

    def get_workspace(self, chat_id: str) -> Optional[Workspace]:
        chat_id = validate_identifier(chat_id, "chat id")
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM workspaces WHERE chat_id = ?", (chat_id,)
            ).fetchone()
        return self._row_to_workspace(row) if row else None

    def get_or_create_workspace(self, chat_id: str, locale: str = "en", timezone_name: str = "UTC") -> Workspace:
        chat_id = validate_identifier(chat_id, "chat id")
        candidate = Workspace(None, chat_id, locale, timezone_name)
        now = utc_now()
        with self.transaction() as conn:
            conn.execute(
                """
                INSERT OR IGNORE INTO workspaces(chat_id, locale, timezone, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (candidate.chat_id, candidate.locale, candidate.timezone_name, iso_utc(now), iso_utc(now)),
            )
            row = conn.execute("SELECT * FROM workspaces WHERE chat_id = ?", (chat_id,)).fetchone()
        return self._row_to_workspace(row)

    def update_workspace(self, workspace_id: int, *, locale: str, timezone_name: str) -> Workspace:
        current = self._workspace_by_id(workspace_id)
        updated = Workspace(current.id, current.chat_id, locale, timezone_name, current.created_at, utc_now())
        with self.transaction() as conn:
            conn.execute(
                "UPDATE workspaces SET locale = ?, timezone = ?, updated_at = ? WHERE id = ?",
                (updated.locale, updated.timezone_name, iso_utc(updated.updated_at), workspace_id),
            )
            row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        return self._row_to_workspace(row)

    def update_workspace_with_event(
        self, workspace_id: int, *, locale: str, timezone_name: str, actor: str
    ) -> Workspace:
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            row_before = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
            if row_before is None:
                raise StorageError("workspace was not found")
            current = self._row_to_workspace(row_before)
            updated = Workspace(current.id, current.chat_id, locale, timezone_name, current.created_at, utc_now())
            conn.execute(
                "UPDATE workspaces SET locale = ?, timezone = ?, updated_at = ? WHERE id = ?",
                (updated.locale, updated.timezone_name, iso_utc(updated.updated_at), workspace_id),
            )
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, NULL, ?, ?, ?)",
                (workspace_id, actor, "settings", iso_utc(utc_now())),
            )
            row = conn.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        return self._row_to_workspace(row)

    def insert_task(self, task: Task) -> Task:
        if task.id is not None:
            raise ValidationError("new task must not have an id")
        created = task.created_at
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks(workspace_id, title, details, assignee, creator, tags_json,
                                  due_at, status, created_at, updated_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.workspace_id,
                    task.title,
                    task.details,
                    task.assignee,
                    task.creator,
                    json.dumps(list(task.tags), ensure_ascii=False),
                    iso_utc(task.due_at) if task.due_at else None,
                    task.status.value,
                    iso_utc(created),
                    iso_utc(task.updated_at),
                    iso_utc(task.completed_at) if task.completed_at else None,
                ),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return self._row_to_task(row)

    def insert_task_with_event(self, task: Task, actor: str, action: str = "create") -> Task:
        """Insert a task and its audit event in one SQLite transaction."""
        if task.id is not None:
            raise ValidationError("new task must not have an id")
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tasks(workspace_id, title, details, assignee, creator, tags_json,
                                  due_at, status, created_at, updated_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.workspace_id, task.title, task.details, task.assignee, task.creator,
                    json.dumps(list(task.tags), ensure_ascii=False),
                    iso_utc(task.due_at) if task.due_at else None, task.status.value,
                    iso_utc(task.created_at), iso_utc(task.updated_at),
                    iso_utc(task.completed_at) if task.completed_at else None,
                ),
            )
            task_id = int(cursor.lastrowid)
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, ?, ?, ?, ?)",
                (task.workspace_id, task_id, actor, action, iso_utc(utc_now())),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        return self._row_to_task(row)

    def get_task(self, workspace_id: int, task_id: int) -> Optional[Task]:
        if task_id <= 0:
            raise ValidationError("task id must be positive")
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM tasks WHERE workspace_id = ? AND id = ?", (workspace_id, task_id)
            ).fetchone()
        return self._row_to_task(row) if row else None

    def update_task(self, task: Task) -> Task:
        if task.id is None:
            raise ValidationError("task id is required")
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                UPDATE tasks SET title = ?, details = ?, assignee = ?, creator = ?, tags_json = ?,
                    due_at = ?, status = ?, updated_at = ?, completed_at = ?
                WHERE workspace_id = ? AND id = ?
                """,
                (
                    task.title,
                    task.details,
                    task.assignee,
                    task.creator,
                    json.dumps(list(task.tags), ensure_ascii=False),
                    iso_utc(task.due_at) if task.due_at else None,
                    task.status.value,
                    iso_utc(task.updated_at),
                    iso_utc(task.completed_at) if task.completed_at else None,
                    task.workspace_id,
                    task.id,
                ),
            )
            if cursor.rowcount != 1:
                raise StorageError("task was not found")
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task.id,)).fetchone()
        return self._row_to_task(row)

    def update_task_with_event(self, task: Task, actor: str, action: str) -> Task:
        """Update a task and append its event atomically."""
        if task.id is None:
            raise ValidationError("task id is required")
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            cursor = conn.execute(
                """
                UPDATE tasks SET title = ?, details = ?, assignee = ?, creator = ?, tags_json = ?,
                    due_at = ?, status = ?, updated_at = ?, completed_at = ?
                WHERE workspace_id = ? AND id = ?
                """,
                (
                    task.title, task.details, task.assignee, task.creator,
                    json.dumps(list(task.tags), ensure_ascii=False),
                    iso_utc(task.due_at) if task.due_at else None, task.status.value,
                    iso_utc(task.updated_at), iso_utc(task.completed_at) if task.completed_at else None,
                    task.workspace_id, task.id,
                ),
            )
            if cursor.rowcount != 1:
                raise StorageError("task was not found")
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, ?, ?, ?, ?)",
                (task.workspace_id, task.id, actor, action, iso_utc(utc_now())),
            )
            row = conn.execute("SELECT * FROM tasks WHERE id = ?", (task.id,)).fetchone()
        return self._row_to_task(row)

    def set_task_status_with_event(
        self, workspace_id: int, task_id: int, actor: str, status: TaskStatus
    ) -> Optional[Task]:
        """Atomically read, transition, and audit a task status.

        If the task is already in ``status``, the existing row is returned and
        no event is appended. This makes retries idempotent under concurrency.
        """
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM tasks WHERE workspace_id = ? AND id = ?", (workspace_id, task_id)
            ).fetchone()
            if row is None:
                return None
            current = self._row_to_task(row)
            if current.status is status:
                return current
            changed = current.with_status(status)
            conn.execute(
                """
                UPDATE tasks SET status = ?, updated_at = ?, completed_at = ?
                WHERE workspace_id = ? AND id = ?
                """,
                (
                    changed.status.value, iso_utc(changed.updated_at),
                    iso_utc(changed.completed_at) if changed.completed_at else None,
                    workspace_id, task_id,
                ),
            )
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, ?, ?, ?, ?)",
                (workspace_id, task_id, actor, f"status:{status.value}", iso_utc(utc_now())),
            )
            fresh = conn.execute("SELECT * FROM tasks WHERE workspace_id = ? AND id = ?", (workspace_id, task_id)).fetchone()
        return self._row_to_task(fresh)

    def delete_task(self, workspace_id: int, task_id: int) -> bool:
        with self.transaction() as conn:
            cursor = conn.execute(
                "DELETE FROM tasks WHERE workspace_id = ? AND id = ?", (workspace_id, task_id)
            )
            return cursor.rowcount == 1

    def delete_task_with_event(self, workspace_id: int, task_id: int, actor: str) -> bool:
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            cursor = conn.execute(
                "DELETE FROM tasks WHERE workspace_id = ? AND id = ?", (workspace_id, task_id)
            )
            if cursor.rowcount != 1:
                return False
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, NULL, ?, ?, ?)",
                (workspace_id, actor, f"delete:{task_id}", iso_utc(utc_now())),
            )
            return True

    def list_tasks(
        self,
        workspace_id: int,
        *,
        status: Optional[TaskStatus] = None,
        assignee: Optional[str] = None,
        query: Optional[str] = None,
        overdue_before: Optional[datetime] = None,
        limit: int = 100,
    ) -> list[Task]:
        if not 1 <= limit <= 500:
            raise ValidationError("limit must be between 1 and 500")
        clauses = ["workspace_id = ?"]
        args: list[Any] = [workspace_id]
        if status is not None:
            clauses.append("status = ?")
            args.append(status.value)
        if assignee is not None:
            clauses.append("assignee = ?")
            args.append(validate_identifier(assignee, "assignee"))
        if query:
            safe_query = query.strip()
            if len(safe_query) > 200:
                raise ValidationError("search query is too long")
            clauses.append("(title LIKE ? ESCAPE '\\' OR details LIKE ? ESCAPE '\\')")
            escaped = safe_query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            args.extend([f"%{escaped}%", f"%{escaped}%"])
        if overdue_before is not None:
            clauses.extend(["status = 'open'", "due_at IS NOT NULL", "due_at <= ?"])
            args.append(iso_utc(overdue_before))
        where = " AND ".join(clauses)
        with self._lock:
            rows = self._connection.execute(
                f"SELECT * FROM tasks WHERE {where} ORDER BY CASE WHEN due_at IS NULL THEN 1 ELSE 0 END, due_at, id LIMIT ?",
                (*args, limit),
            ).fetchall()
        return [self._row_to_task(row) for row in rows]

    def record_event(self, workspace_id: int, task_id: Optional[int], actor: str, action: str) -> None:
        validate_identifier(actor, "actor")
        if not action or len(action) > 80 or "\x00" in action:
            raise ValidationError("invalid event action")
        with self.transaction() as conn:
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, ?, ?, ?, ?)",
                (workspace_id, task_id, actor, action, iso_utc(utc_now())),
            )

    def task_stats(self, workspace_id: int) -> dict[str, int]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT status, COUNT(*) AS count FROM tasks WHERE workspace_id = ? GROUP BY status",
                (workspace_id,),
            ).fetchall()
        result = {"open": 0, "done": 0, "total": 0}
        for row in rows:
            result[row["status"]] = int(row["count"])
        result["total"] = result["open"] + result["done"]
        return result

    def due_tasks(self, workspace_id: int, before: datetime, *, limit: int = 100) -> list[Task]:
        return self.list_tasks(workspace_id, overdue_before=before, limit=limit)

    def export_workspace(self, workspace_id: int) -> dict[str, Any]:
        with self._lock:
            workspace = self._connection.execute(
                "SELECT * FROM workspaces WHERE id = ?", (workspace_id,)
            ).fetchone()
            if workspace is None:
                raise StorageError("workspace was not found")
            tasks = self._connection.execute(
                "SELECT * FROM tasks WHERE workspace_id = ? ORDER BY id", (workspace_id,)
            ).fetchall()
            events = self._connection.execute(
                "SELECT task_id, actor, action, created_at FROM events WHERE workspace_id = ? ORDER BY id",
                (workspace_id,),
            ).fetchall()
        return {
            "format": "task-lantern",
            "version": 1,
            "workspace": {
                "chat_id": workspace["chat_id"],
                "locale": workspace["locale"],
                "timezone": workspace["timezone"],
                "created_at": workspace["created_at"],
                "updated_at": workspace["updated_at"],
            },
            "tasks": [self._task_to_export(row) for row in tasks],
            "events": [dict(row) for row in events],
        }

    def replace_workspace_tasks(self, workspace_id: int, tasks: Sequence[Task], actor: str) -> int:
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            conn.execute("DELETE FROM tasks WHERE workspace_id = ?", (workspace_id,))
            inserted = 0
            for task in tasks:
                if task.workspace_id != workspace_id:
                    raise ValidationError("task belongs to another workspace")
                conn.execute(
                    """
                    INSERT INTO tasks(id, workspace_id, title, details, assignee, creator, tags_json,
                                      due_at, status, created_at, updated_at, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        task.id,
                        task.workspace_id,
                        task.title,
                        task.details,
                        task.assignee,
                        task.creator,
                        json.dumps(list(task.tags), ensure_ascii=False),
                        iso_utc(task.due_at) if task.due_at else None,
                        task.status.value,
                        iso_utc(task.created_at),
                        iso_utc(task.updated_at),
                        iso_utc(task.completed_at) if task.completed_at else None,
                    ),
                )
                inserted += 1
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, NULL, ?, ?, ?)",
                (workspace_id, actor, f"import_replace:{inserted}", iso_utc(utc_now())),
            )
        return inserted

    def append_import_tasks(self, workspace_id: int, tasks: Sequence[Task], actor: str) -> int:
        """Append validated imported tasks atomically, assigning fresh ids."""
        validate_identifier(actor, "actor")
        with self.transaction() as conn:
            inserted = 0
            for task in tasks:
                if task.workspace_id != workspace_id:
                    raise ValidationError("task belongs to another workspace")
                cursor = conn.execute(
                    """
                    INSERT INTO tasks(workspace_id, title, details, assignee, creator, tags_json,
                                      due_at, status, created_at, updated_at, completed_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        workspace_id, task.title, task.details, task.assignee, task.creator,
                        json.dumps(list(task.tags), ensure_ascii=False),
                        iso_utc(task.due_at) if task.due_at else None, task.status.value,
                        iso_utc(task.created_at), iso_utc(task.updated_at),
                        iso_utc(task.completed_at) if task.completed_at else None,
                    ),
                )
                conn.execute(
                    "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, ?, ?, ?, ?)",
                    (workspace_id, int(cursor.lastrowid), actor, "import_append", iso_utc(utc_now())),
                )
                inserted += 1
            conn.execute(
                "INSERT INTO events(workspace_id, task_id, actor, action, created_at) VALUES (?, NULL, ?, ?, ?)",
                (workspace_id, actor, f"import_append_total:{inserted}", iso_utc(utc_now())),
            )
        return inserted

    def _workspace_by_id(self, workspace_id: int) -> Workspace:
        with self._lock:
            row = self._connection.execute("SELECT * FROM workspaces WHERE id = ?", (workspace_id,)).fetchone()
        if row is None:
            raise StorageError("workspace was not found")
        return self._row_to_workspace(row)

    @staticmethod
    def _row_to_workspace(row: sqlite3.Row) -> Workspace:
        return Workspace(
            int(row["id"]), row["chat_id"], row["locale"], row["timezone"],
            parse_iso_utc(row["created_at"]) or utc_now(), parse_iso_utc(row["updated_at"]) or utc_now()
        )

    @staticmethod
    def _row_to_task(row: sqlite3.Row) -> Task:
        try:
            tags = json.loads(row["tags_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise StorageError("task has invalid tag data") from exc
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise StorageError("task has invalid tag data")
        return Task(
            int(row["id"]),
            int(row["workspace_id"]),
            row["title"],
            row["details"],
            row["assignee"],
            row["creator"],
            tuple(tags),
            parse_iso_utc(row["due_at"]),
            TaskStatus(row["status"]),
            parse_iso_utc(row["created_at"]) or utc_now(),
            parse_iso_utc(row["updated_at"]) or utc_now(),
            parse_iso_utc(row["completed_at"]),
        )

    @staticmethod
    def _task_to_export(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": int(row["id"]),
            "title": row["title"],
            "details": row["details"],
            "assignee": row["assignee"],
            "creator": row["creator"],
            "tags": json.loads(row["tags_json"]),
            "due_at": row["due_at"],
            "status": row["status"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "completed_at": row["completed_at"],
        }

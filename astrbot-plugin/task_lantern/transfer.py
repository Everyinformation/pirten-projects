"""Validated JSON export, import, backup, and restore helpers."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import time
from typing import Any, Optional

from .models import Task, TaskStatus, ValidationError, parse_iso_utc, validate_bounded_text, validate_identifier
from .scheduling import get_timezone
from .service import TaskService


MAX_TRANSFER_BYTES = 5 * 1024 * 1024
MAX_TRANSFER_TASKS = 10_000


class TransferError(ValueError):
    """Raised when a transfer document or path is unsafe or invalid."""


def resolve_transfer_path(base_dir: str | Path, supplied: Optional[str], *, for_write: bool) -> Path:
    base = Path(base_dir).expanduser()
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise TransferError("backup directory is not usable") from exc
    if supplied is None or not str(supplied).strip():
        supplied = f"task-lantern-{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}.json"
    candidate_text = str(supplied).strip()
    candidate = Path(candidate_text)
    if candidate.is_absolute() or "\x00" in candidate_text:
        raise TransferError("transfer path must be relative to the backup directory")
    if candidate.suffix.lower() != ".json":
        raise TransferError("transfer path must end in .json")
    if any(part in {"", ".", ".."} for part in candidate.parts):
        raise TransferError("transfer path contains an invalid component")
    resolved_base = base.resolve()
    lexical = base / candidate
    current = lexical
    while current != base:
        if current.exists() and current.is_symlink():
            raise TransferError("symlink transfer path components are not allowed")
        current = current.parent
    if base.exists() and base.is_symlink():
        raise TransferError("symlink backup directories are not allowed")
    resolved = (base / candidate).resolve()
    try:
        resolved.relative_to(resolved_base)
    except ValueError as exc:
        raise TransferError("transfer path escapes the backup directory") from exc
    if resolved.exists() and resolved.is_symlink():
        raise TransferError("symlink transfer paths are not allowed")
    return resolved


def _read_json(path: Path) -> dict[str, Any]:
    try:
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(path, flags)
    except OSError as exc:
        raise TransferError("could not open transfer file") from exc
    try:
        with os.fdopen(fd, "rb") as handle:
            raw = handle.read(MAX_TRANSFER_BYTES + 1)
    except OSError as exc:
        raise TransferError("could not read transfer file") from exc
    if len(raw) > MAX_TRANSFER_BYTES:
        raise TransferError("transfer file is too large")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TransferError("transfer file is not valid UTF-8 JSON") from exc
    if not isinstance(payload, dict):
        raise TransferError("transfer document must be an object")
    return payload


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8")
    if len(encoded) > MAX_TRANSFER_BYTES:
        raise TransferError("export is too large")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    try:
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        fd = os.open(temp, flags, 0o600)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(encoded)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, path)
        except Exception:
            try:
                temp.unlink()
            except FileNotFoundError:
                pass
            raise
    except FileExistsError as exc:
        raise TransferError("another export is already in progress") from exc
    except OSError as exc:
        raise TransferError("could not write transfer file") from exc
    try:
        path.chmod(0o600)
    except OSError:
        pass


def validate_document(payload: dict[str, Any], *, expected_chat_id: Optional[str] = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    if payload.get("format") != "task-lantern" or type(payload.get("version")) is not int or payload.get("version") != 1:
        raise TransferError("unsupported transfer format")
    workspace = payload.get("workspace")
    tasks = payload.get("tasks")
    if not isinstance(workspace, dict) or not isinstance(tasks, list):
        raise TransferError("transfer document is missing workspace or tasks")
    chat_id = workspace.get("chat_id")
    if expected_chat_id is not None and chat_id != expected_chat_id:
        raise TransferError("transfer belongs to another chat")
    if not isinstance(chat_id, str) or not 1 <= len(chat_id) <= 160 or "\x00" in chat_id:
        raise TransferError("invalid workspace chat id")
    try:
        validate_identifier(chat_id, "chat id")
        timezone_name = validate_bounded_text(workspace.get("timezone"), "timezone", 64, required=True)
        get_timezone(timezone_name)
    except (ValidationError, TypeError) as exc:
        raise TransferError("invalid workspace settings") from exc
    if workspace.get("locale") not in {"en", "zh"} or not isinstance(workspace.get("timezone"), str):
        raise TransferError("invalid workspace settings")
    if len(tasks) > MAX_TRANSFER_TASKS:
        raise TransferError("too many tasks in transfer")
    seen: set[int] = set()
    for raw in tasks:
        if not isinstance(raw, dict):
            raise TransferError("each task must be an object")
        task_id = raw.get("id")
        if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id <= 0 or task_id in seen:
            raise TransferError("task ids must be unique positive integers")
        seen.add(task_id)
        required = ("title", "details", "creator", "tags", "status", "created_at", "updated_at")
        if any(key not in raw for key in required):
            raise TransferError("task is missing required fields")
        if not isinstance(raw["title"], str) or not isinstance(raw["details"], str):
            raise TransferError("task text fields are invalid")
        if not isinstance(raw["creator"], str) or not isinstance(raw["tags"], list):
            raise TransferError("task ownership or tags are invalid")
        if raw.get("assignee") is not None and not isinstance(raw["assignee"], str):
            raise TransferError("task assignee is invalid")
        if not all(isinstance(tag, str) for tag in raw["tags"]):
            raise TransferError("task tags are invalid")
        if raw["status"] not in {"open", "done"}:
            raise TransferError("task status is invalid")
        try:
            for key in ("created_at", "updated_at"):
                if not isinstance(raw[key], str) or parse_iso_utc(raw[key]) is None:
                    raise TransferError("task timestamps are invalid")
            if raw.get("due_at") is not None and (not isinstance(raw["due_at"], str) or parse_iso_utc(raw["due_at"]) is None):
                raise TransferError("task due timestamp is invalid")
            if raw.get("completed_at") is not None and (not isinstance(raw["completed_at"], str) or parse_iso_utc(raw["completed_at"]) is None):
                raise TransferError("task completion timestamp is invalid")
        except (ValidationError, TypeError, AttributeError) as exc:
            raise TransferError("task timestamps are invalid") from exc
        if raw["status"] == "done" and raw.get("completed_at") is None:
            raise TransferError("done task must have a completion timestamp")
        if raw["status"] == "open" and raw.get("completed_at") is not None:
            raise TransferError("open task cannot have a completion timestamp")
    return workspace, tasks


def export_to_file(service: TaskService, chat_id: str, base_dir: str | Path, supplied: Optional[str] = None) -> Path:
    path = resolve_transfer_path(base_dir, supplied, for_write=True)
    payload = service.export_data(chat_id)
    _write_json(path, payload)
    return path


def import_from_file(
    service: TaskService,
    chat_id: str,
    actor: str,
    base_dir: str | Path,
    supplied: str,
    *,
    replace: bool = False,
) -> int:
    path = resolve_transfer_path(base_dir, supplied, for_write=False)
    payload = _read_json(path)
    workspace, raw_tasks = validate_document(payload, expected_chat_id=chat_id)
    parsed: list[Task] = []
    try:
        for raw in raw_tasks:
            parsed.append(
                Task(
                    int(raw["id"]),
                    1,
                    raw["title"],
                    raw["details"],
                    raw.get("assignee"),
                    raw["creator"],
                    tuple(raw["tags"]),
                    parse_iso_utc(raw.get("due_at")),
                    TaskStatus(raw["status"]),
                    parse_iso_utc(raw["created_at"]),
                    parse_iso_utc(raw["updated_at"]),
                    parse_iso_utc(raw.get("completed_at")),
                )
            )
    except (ValidationError, TypeError, AttributeError, ValueError) as exc:
        raise TransferError("transfer contains an invalid task") from exc
    if replace:
        return service.replace_tasks(chat_id, actor, parsed)
    return service.append_tasks(chat_id, actor, parsed)

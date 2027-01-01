"""Download state machine with an injected fetcher and local path guards."""
from __future__ import annotations
from dataclasses import dataclass, asdict
import json, os, re, tempfile
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import urlsplit, unquote

_BAD_NAME = re.compile(r"[\x00-\x1f<>:\"/\\|?*]")
def sanitize_filename(name: str, default: str = "download") -> str:
    name = unquote(str(name)).strip().replace("..", "_")
    name = _BAD_NAME.sub("_", name).strip(" .")
    return (name or default)[:240]

def filename_from_url(url: str) -> str:
    base = Path(urlsplit(url).path).name
    return sanitize_filename(base or "download")

def collision_free_path(directory: str | Path, filename: str) -> Path:
    root = Path(directory).resolve(); root.mkdir(parents=True, exist_ok=True)
    candidate = (root / sanitize_filename(filename)).resolve()
    if root not in candidate.parents: raise ValueError("download path escapes directory")
    stem, suffix = candidate.stem, candidate.suffix; index = 1
    while candidate.exists():
        candidate = root / f"{stem} ({index}){suffix}"; index += 1
    return candidate

@dataclass
class DownloadTask:
    url: str
    path: str
    total: int | None = None
    received: int = 0
    status: str = "pending"
    error: str = ""
    @property
    def progress(self) -> float | None: return self.received / self.total if self.total and self.total > 0 else None

class DownloadManager:
    def __init__(self, directory: str | Path, state_path: str | Path | None = None):
        self.directory = Path(directory).resolve(); self.directory.mkdir(parents=True, exist_ok=True); self.state_path = Path(state_path) if state_path else None; self.tasks: list[DownloadTask] = []
    def new_task(self, url: str, filename: str | None = None, total: int | None = None) -> DownloadTask:
        path = collision_free_path(self.directory, filename or filename_from_url(url)); task = DownloadTask(url, str(path), total=total); self.tasks.append(task); self._save(); return task
    def start(self, task: DownloadTask, fetcher: Callable[[str, int], Iterable[bytes]], *, on_progress: Callable[[DownloadTask], None] | None = None, cancel: Callable[[], bool] | None = None) -> DownloadTask:
        path = Path(task.path).resolve()
        if self.directory not in path.parents: task.status="failed"; task.error="path escapes download directory"; return task
        offset = path.stat().st_size if path.exists() else 0; task.received = offset
        if cancel and cancel():
            task.status = "cancelled"; self._save(); return task
        task.status = "running"; self._save()
        try:
            with path.open("ab" if offset else "wb") as handle:
                for chunk in fetcher(task.url, offset):
                    if cancel and cancel(): task.status="cancelled"; self._save(); return task
                    if not isinstance(chunk, (bytes, bytearray)): raise TypeError("fetcher yielded non-bytes")
                    handle.write(chunk); task.received += len(chunk)
                    if on_progress: on_progress(task)
            task.status = "complete"; self._save(); return task
        except Exception as exc:
            task.status="failed"; task.error=str(exc); self._save(); return task
    def cancel(self, task: DownloadTask) -> None: task.status="cancelled"; self._save()
    def _save(self) -> None:
        if not self.state_path: return
        self.state_path.parent.mkdir(parents=True, exist_ok=True); self.state_path.write_text(json.dumps([asdict(t) for t in self.tasks], indent=2), encoding="utf-8")
    def load(self) -> list[DownloadTask]:
        if not self.state_path: return self.tasks
        try: raw=json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError,ValueError,TypeError): return self.tasks
        if isinstance(raw,list):
            for item in raw:
                if isinstance(item,dict) and isinstance(item.get("url"),str) and isinstance(item.get("path"),str):
                    try:
                        received = int(item.get("received", 0)); total = item.get("total")
                        if total is not None: total = int(total)
                        if received < 0 or (total is not None and total < 0): continue
                        status = item.get("status", "pending")
                        if status not in {"pending", "running", "complete", "cancelled", "failed"}: status = "pending"
                        self.tasks.append(DownloadTask(item["url"],item["path"],total,received,status,str(item.get("error", ""))))
                    except (TypeError, ValueError):
                        continue
        return self.tasks

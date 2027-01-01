"""Atomic, tolerant session JSON persistence."""
from __future__ import annotations
import json
import os
import tempfile
from dataclasses import fields
from pathlib import Path
from .tabs import Tab, TabManager

def _tab(value: object) -> Tab | None:
    if not isinstance(value, dict): return None
    try:
        known = {f.name for f in fields(Tab)}
        data = {k: v for k, v in value.items() if k in known}
        if not isinstance(data.get("url", "about:newtab"), str): return None
        if "history_urls" in data and not isinstance(data["history_urls"], list): return None
        data["history_urls"] = [x for x in data.get("history_urls", []) if isinstance(x, str)]
        data["pinned"] = bool(data.get("pinned", False))
        data["private"] = bool(data.get("private", False))
        return Tab(**data)
    except (TypeError, ValueError):
        return None

def save_session(manager: TabManager, path: str | os.PathLike[str]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=target.name + ".", dir=str(target.parent), text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(manager.to_dict(), handle, ensure_ascii=False, indent=2)
            handle.flush(); os.fsync(handle.fileno())
        os.replace(temp, target)
    finally:
        if os.path.exists(temp): os.unlink(temp)

def load_session(path: str | os.PathLike[str]) -> TabManager:
    try:
        with open(path, encoding="utf-8") as handle: raw = json.load(handle)
    except (OSError, ValueError, TypeError, RecursionError):
        return TabManager()
    if not isinstance(raw, dict): return TabManager()
    tabs = [_tab(x) for x in raw.get("tabs", [])]
    tabs = [x for x in tabs if x is not None]
    if not tabs: tabs = [Tab()]
    closed = [_tab(x) for x in raw.get("recently_closed", [])]
    manager = TabManager(tabs, [x for x in closed if x is not None])
    active = raw.get("active_id")
    if isinstance(active, str) and any(t.tab_id == active for t in tabs): manager.active_id = active
    return manager

"""Validated JSON settings with lightweight schema migration."""
from __future__ import annotations
import json, os, tempfile
from pathlib import Path
from typing import Any

DEFAULTS = {"version": 2, "homepage": "about:home", "newtab": "about:newtab", "search_engine": "google", "javascript": True, "desktop_ua": False, "download_dir": "downloads", "theme": "system"}
ALLOWED = {"homepage": str, "newtab": str, "search_engine": str, "javascript": bool, "desktop_ua": bool, "download_dir": str, "theme": str}

class SettingsStore:
    def __init__(self, path: str | os.PathLike[str] | None = None):
        self.path = Path(path) if path else None; self.data = dict(DEFAULTS)
        if self.path: self.load()
    def load(self) -> dict:
        if not self.path: return self.data
        try: raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError): raw = {}
        if not isinstance(raw, dict): raw = {}
        version = raw.get("version", 1)
        if version == 1 and "start_page" in raw and "homepage" not in raw: raw["homepage"] = raw["start_page"]
        self.data = dict(DEFAULTS)
        for key, typ in ALLOWED.items():
            if isinstance(raw.get(key), typ) and (key not in {"theme", "search_engine"} or raw[key]): self.data[key] = raw[key]
        self.data["version"] = 2; return self.data
    def get(self, key: str, default: Any = None) -> Any: return self.data.get(key, default)
    def set(self, key: str, value: Any) -> None:
        if key not in ALLOWED or not isinstance(value, ALLOWED[key]): raise ValueError(f"invalid setting: {key}")
        if key == "theme" and value not in {"system", "light", "dark"}: raise ValueError("invalid theme")
        self.data[key] = value
    def update(self, values: dict[str, Any]) -> None:
        for key, value in values.items(): self.set(key, value)
    def save(self) -> None:
        if not self.path: return
        self.path.parent.mkdir(parents=True, exist_ok=True); fd, tmp = tempfile.mkstemp(dir=self.path.parent, text=True)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(self.data, f, ensure_ascii=False, indent=2); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

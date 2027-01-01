"""Offline privacy policy models used by desktop and Android shells."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
import shutil
from pathlib import Path
from urllib.parse import urlsplit

class CookiePolicy(str, Enum):
    ALLOW_ALL = "allow_all"
    BLOCK_THIRD_PARTY = "block_third_party"
    BLOCK_ALL = "block_all"

@dataclass
class BlockList:
    blocked: set[str] = field(default_factory=set)
    allowed: set[str] = field(default_factory=set)
    def __post_init__(self):
        self.blocked = {_clean_domain(x) for x in self.blocked if _clean_domain(x)}
        self.allowed = {_clean_domain(x) for x in self.allowed if _clean_domain(x)}
    @classmethod
    def from_lines(cls, text: str) -> "BlockList":
        blocked = set()
        for line in text.splitlines():
            line = line.strip().lower()
            if not line or line.startswith("#"): continue
            if line.startswith("||"): line = line[2:]
            line = line.split("^", 1)[0].split("/", 1)[0]
            if line and line not in {"localhost", "0.0.0.0", "127.0.0.1"}: blocked.add(line)
        return cls(blocked)
    def matches(self, host_or_url: str) -> bool:
        host = urlsplit(host_or_url).hostname or host_or_url.split("/", 1)[0]
        host = host.lower().rstrip(".")
        if not host: return False
        if any(_domain_is(host, allow) for allow in self.allowed): return False
        return any(_domain_is(host, rule) for rule in self.blocked)
    def allow(self, domain: str) -> None: self.allowed.add(_clean_domain(domain))

def _clean_domain(value: str) -> str:
    value = value.strip().lower().lstrip(".")
    return value if value and " " not in value else ""

def _domain_is(host: str, rule: str) -> bool: return host == rule or host.endswith("." + rule)

@dataclass
class PrivacyState:
    private: bool = False
    cookies: CookiePolicy = CookiePolicy.BLOCK_THIRD_PARTY
    trackers: BlockList = field(default_factory=BlockList)
    def should_send_cookie(self, *, same_site: bool) -> bool:
        return self.cookies == CookiePolicy.ALLOW_ALL or (self.cookies == CookiePolicy.BLOCK_THIRD_PARTY and same_site)
    def should_block_request(self, url: str) -> bool: return self.trackers.matches(url)

CLEAR_SCOPES = frozenset({"history", "cookies", "cache", "downloads", "bookmarks", "session"})
def clear_data(scopes: set[str], *, data_dir: str | Path, history=None, bookmarks=None) -> set[str]:
    unknown = set(scopes) - CLEAR_SCOPES
    if unknown: raise ValueError(f"unknown clear scope: {sorted(unknown)}")
    root = Path(data_dir); root.mkdir(parents=True, exist_ok=True); cleared = set()
    if "history" in scopes and history is not None: history.clear(); cleared.add("history")
    if "bookmarks" in scopes and bookmarks is not None: bookmarks.root.children.clear(); cleared.add("bookmarks")
    for scope in scopes - {"history", "bookmarks"}:
        target = root / scope
        if target.is_dir(): shutil.rmtree(target)
        elif target.exists(): target.unlink()
        cleared.add(scope)
    return cleared

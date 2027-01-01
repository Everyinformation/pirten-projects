"""Tab and recently-closed state models."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
import time
import uuid
from typing import Optional

@dataclass
class Tab:
    url: str = "about:newtab"
    title: str = "New Tab"
    pinned: bool = False
    private: bool = False
    tab_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    created: float = field(default_factory=time.time)
    history_index: int = 0
    history_urls: list[str] = field(default_factory=list)

    def navigate(self, url: str, title: str = "") -> None:
        if self.history_urls and self.history_index < len(self.history_urls) - 1:
            self.history_urls = self.history_urls[: self.history_index + 1]
        self.history_urls.append(url)
        self.history_index = len(self.history_urls) - 1
        self.url = url
        if title:
            self.title = title

    def back(self) -> Optional[str]:
        if self.history_index <= 0:
            return None
        self.history_index -= 1
        self.url = self.history_urls[self.history_index]
        return self.url

    def forward(self) -> Optional[str]:
        if self.history_index >= len(self.history_urls) - 1:
            return None
        self.history_index += 1
        self.url = self.history_urls[self.history_index]
        return self.url

class TabManager:
    def __init__(self, tabs: Optional[list[Tab]] = None, recently_closed: Optional[list[Tab]] = None):
        self.tabs = tabs or [Tab()]
        self.active_id = self.tabs[0].tab_id
        self.recently_closed = recently_closed or []

    @property
    def active(self) -> Tab:
        for tab in self.tabs:
            if tab.tab_id == self.active_id:
                return tab
        self.active_id = self.tabs[0].tab_id
        return self.tabs[0]

    def add(self, url: str = "about:newtab", *, pinned: bool = False, private: bool = False) -> Tab:
        tab = Tab(url=url, pinned=pinned, private=private)
        if url != "about:newtab":
            tab.history_urls = [url]
        self.tabs.append(tab)
        self.active_id = tab.tab_id
        return tab

    def close(self, tab_id: Optional[str] = None) -> Optional[Tab]:
        tab_id = tab_id or self.active_id
        if len(self.tabs) == 1 and self.tabs[0].tab_id == tab_id:
            return None
        for idx, tab in enumerate(self.tabs):
            if tab.tab_id == tab_id:
                if tab.pinned:
                    return None
                removed = self.tabs.pop(idx)
                self.recently_closed.insert(0, removed)
                self.recently_closed = self.recently_closed[:20]
                if self.active_id == tab_id:
                    self.active_id = self.tabs[min(idx, len(self.tabs) - 1)].tab_id
                return removed
        return None

    def reopen_last_closed(self) -> Optional[Tab]:
        if not self.recently_closed:
            return None
        old = self.recently_closed.pop(0)
        tab = Tab(**{k: v for k, v in asdict(old).items() if k in Tab.__dataclass_fields__})
        tab.tab_id = uuid.uuid4().hex
        self.tabs.append(tab)
        self.active_id = tab.tab_id
        return tab

    def pin(self, tab_id: Optional[str] = None, pinned: bool = True) -> bool:
        tab_id = tab_id or self.active_id
        for tab in self.tabs:
            if tab.tab_id == tab_id:
                tab.pinned = pinned
                return True
        return False

    def to_dict(self) -> dict:
        return {"tabs": [asdict(t) for t in self.tabs], "active_id": self.active_id,
                "recently_closed": [asdict(t) for t in self.recently_closed]}

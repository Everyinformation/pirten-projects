"""Search engine templates and safe query URL generation."""
from __future__ import annotations
from dataclasses import dataclass
from urllib.parse import quote, urlsplit

@dataclass(frozen=True)
class SearchEngine:
    name: str
    template: str
    suggestions: str | None = None
    def search_url(self, query: str) -> str:
        if "%s" not in self.template: raise ValueError("template lacks %s")
        parsed = urlsplit(self.template.replace("%s", "placeholder", 1))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc: raise ValueError("unsafe search template")
        return self.template.replace("%s", quote(str(query), safe=""), 1)

ENGINES = {"google": SearchEngine("Google", "https://www.google.com/search?q=%s"), "duckduckgo": SearchEngine("DuckDuckGo", "https://duckduckgo.com/?q=%s"), "bing": SearchEngine("Bing", "https://www.bing.com/search?q=%s")}

def get_engine(name: str) -> SearchEngine:
    try: return ENGINES[name.lower()]
    except KeyError as exc: raise ValueError("unknown search engine") from exc

def search_url(query: str, engine: str = "google") -> str: return get_engine(engine).search_url(query)

"""SQLite browsing history with parameterized queries and bounded storage."""
from __future__ import annotations
import sqlite3
import time
from pathlib import Path
from typing import Iterable

class HistoryStore:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self.db = sqlite3.connect(self.path)
        try:
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.execute("""CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL DEFAULT '',
                visited REAL NOT NULL, private INTEGER NOT NULL DEFAULT 0)""")
            self.db.execute("CREATE INDEX IF NOT EXISTS visits_url_idx ON visits(url)")
            self.db.commit()
        except sqlite3.DatabaseError:
            self.db.close()
            if self.path != ":memory:":
                try: Path(self.path).rename(self.path + ".corrupt")
                except OSError: pass
            self.db = sqlite3.connect(":memory:"); self.db.row_factory = sqlite3.Row
            self.db.execute("CREATE TABLE visits (id INTEGER PRIMARY KEY, url TEXT NOT NULL, title TEXT NOT NULL DEFAULT '', visited REAL NOT NULL, private INTEGER NOT NULL DEFAULT 0)")
            self.db.execute("CREATE INDEX visits_url_idx ON visits(url)"); self.db.commit()

    def add_visit(self, url: str, title: str = "", *, private: bool = False, when: float | None = None) -> None:
        if private: return
        self.db.execute("INSERT INTO visits(url,title,visited,private) VALUES(?,?,?,0)", (url, title, when or time.time()))
        self.db.commit()

    def search(self, query: str = "", limit: int = 50) -> list[dict]:
        limit = max(1, min(int(limit), 1000)); pattern = f"%{query}%"
        rows = self.db.execute("""SELECT url,title,COUNT(*) AS visit_count,MAX(visited) AS last_visited
            FROM visits WHERE url LIKE ? OR title LIKE ? GROUP BY url,title ORDER BY last_visited DESC LIMIT ?""",
            (pattern, pattern, limit)).fetchall()
        return [dict(row) for row in rows]

    def visit_count(self, url: str) -> int:
        row = self.db.execute("SELECT COUNT(*) AS n FROM visits WHERE url=?", (url,)).fetchone()
        return int(row["n"])

    def prune(self, *, older_than: float | None = None, max_rows: int | None = None) -> int:
        removed = 0
        if older_than is not None:
            cur = self.db.execute("DELETE FROM visits WHERE visited < ?", (older_than,)); removed += cur.rowcount
        if max_rows is not None and max_rows >= 0:
            cur = self.db.execute("DELETE FROM visits WHERE id NOT IN (SELECT id FROM visits ORDER BY visited DESC LIMIT ?)", (int(max_rows),)); removed += cur.rowcount
        self.db.commit(); return removed

    def clear(self) -> None:
        self.db.execute("DELETE FROM visits"); self.db.commit()

    def close(self) -> None: self.db.close()

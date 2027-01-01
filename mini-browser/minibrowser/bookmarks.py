"""Bookmark tree and interoperable import/export formats."""
from __future__ import annotations
from dataclasses import dataclass, field
import html
from html.parser import HTMLParser
import json
import time
import uuid
from pathlib import Path

@dataclass
class Bookmark:
    title: str
    url: str = ""
    children: list["Bookmark"] = field(default_factory=list)
    folder: bool = False
    bookmark_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    added: float = field(default_factory=time.time)

    def add(self, item: "Bookmark") -> None:
        if not self.folder: raise ValueError("only folders can contain bookmarks")
        self.children.append(item)

    def to_dict(self) -> dict:
        return {"title": self.title, "url": self.url, "folder": self.folder,
                "bookmark_id": self.bookmark_id, "added": self.added,
                "children": [x.to_dict() for x in self.children]}

    @classmethod
    def from_dict(cls, data: object) -> "Bookmark | None":
        if not isinstance(data, dict) or not isinstance(data.get("title", ""), str): return None
        folder = bool(data.get("folder", False))
        url = data.get("url", "")
        if not isinstance(url, str): return None
        node = cls(data["title"], url, folder=folder)
        if isinstance(data.get("bookmark_id"), str): node.bookmark_id = data["bookmark_id"]
        if isinstance(data.get("added"), (int, float)): node.added = float(data["added"])
        if folder:
            node.children = [x for raw in data.get("children", []) if (x := cls.from_dict(raw)) is not None]
        return node

class BookmarkTree:
    def __init__(self, root: Bookmark | None = None):
        self.root = root or Bookmark("Bookmarks", folder=True)

    def add_folder(self, title: str, parent: Bookmark | None = None) -> Bookmark:
        folder = Bookmark(title, folder=True); (parent or self.root).add(folder); return folder

    def add_bookmark(self, title: str, url: str, parent: Bookmark | None = None) -> Bookmark:
        item = Bookmark(title, url); (parent or self.root).add(item); return item

    def walk(self, node: Bookmark | None = None):
        node = node or self.root
        for child in node.children:
            yield child
            if child.folder: yield from self.walk(child)

    def find_url(self, url: str) -> list[Bookmark]: return [x for x in self.walk() if not x.folder and x.url == url]

    def to_json(self) -> str: return json.dumps(self.root.to_dict(), ensure_ascii=False, indent=2)
    @classmethod
    def from_json(cls, text: str) -> "BookmarkTree":
        try: node = Bookmark.from_dict(json.loads(text))
        except (ValueError, TypeError, RecursionError): node = None
        return cls(node if node and node.folder else None)

    def export_netscape(self) -> str:
        lines = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>', '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">', '<TITLE>Bookmarks</TITLE>', '<H1>Bookmarks</H1>']
        def emit(folder: Bookmark, depth: int):
            pad = "    " * depth; lines.append(f"{pad}<DT><H3>{html.escape(folder.title)}</H3>"); lines.append(f"{pad}<DL><p>")
            for child in folder.children:
                if child.folder: emit(child, depth + 1)
                else: lines.append(f'{pad}    <DT><A HREF="{html.escape(child.url, quote=True)}" ADD_DATE="{int(child.added)}">{html.escape(child.title)}</A>')
            lines.append(f"{pad}</DL><p>")
        emit(self.root, 0); return "\n".join(lines) + "\n"

class _NetscapeParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.root = Bookmark("Bookmarks", folder=True)
        self.stack: list[Bookmark] = [self.root]
        self.pending_folder = ""
        self.current_href = None
        self.current_attrs = {}
        self.text = ""

    def handle_starttag(self, tag, attrs):
        tag = tag.lower(); attrs = dict(attrs)
        if tag == "h3":
            self.text = ""
        elif tag == "a":
            self.current_href = attrs.get("href", "")
            self.current_attrs = attrs
            self.text = ""
        elif tag == "dl" and self.pending_folder:
            folder = Bookmark(self.pending_folder, folder=True)
            self.stack[-1].add(folder)
            self.stack.append(folder)
            self.pending_folder = ""

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag == "h3":
            self.pending_folder = self.text.strip()
        elif tag == "a" and self.current_href is not None:
            item = Bookmark(self.text.strip(), self.current_href)
            self.stack[-1].add(item)
            self.current_href = None
        elif tag == "dl" and len(self.stack) > 1:
            self.stack.pop()

    def handle_data(self, data):
        self.text += data

def import_netscape(text: str) -> BookmarkTree:
    parser = _NetscapeParser(); parser.feed(text); parser.close(); return BookmarkTree(parser.root)

def save_json(tree: BookmarkTree, path: str | Path) -> None: Path(path).write_text(tree.to_json(), encoding="utf-8")
def load_json(path: str | Path) -> BookmarkTree: return BookmarkTree.from_json(Path(path).read_text(encoding="utf-8"))

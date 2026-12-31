"""把 Starlette 与标准库 SQLite、dataclass 和 hashlib 组合起来的示例。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import sqlite3
import sys
import types
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlencode


# 源码检出目录没有由构建过程生成的 starlette._version.py。
# 这个内存中的占位模块只让本地学习示例可以直接运行，不会写入源码目录。
project_root = Path(__file__).resolve().parents[1]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))
if not (project_root / "starlette" / "_version.py").exists():
    version_module = types.ModuleType("starlette._version")
    version_module.__version__ = "0.0.0-local"
    sys.modules["starlette._version"] = version_module

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


@dataclass(frozen=True)
class Item:
    item_id: int
    name: str


database = sqlite3.connect(":memory:")
database.row_factory = sqlite3.Row
database.execute("CREATE TABLE items (item_id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
database.executemany(
    "INSERT INTO items (item_id, name) VALUES (?, ?)",
    [(1, "Ada"), (2, "Grace")],
)
database.commit()


def parse_non_negative_int(request: Request, name: str, default: int) -> int:
    raw_value = request.query_params.get(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{name} must be an integer") from exc
    if value < 0:
        raise HTTPException(status_code=400, detail=f"{name} must be non-negative")
    return value


def row_to_item(row: sqlite3.Row) -> Item:
    return Item(item_id=int(row["item_id"]), name=str(row["name"]))


def etag_for(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return f'"{hashlib.sha256(canonical).hexdigest()}"'


async def list_items(request: Request) -> JSONResponse:
    limit = parse_non_negative_int(request, "limit", 1)
    offset = parse_non_negative_int(request, "offset", 0)
    if limit == 0:
        raise HTTPException(status_code=400, detail="limit must be greater than zero")

    rows = database.execute(
        "SELECT item_id, name FROM items ORDER BY item_id LIMIT ? OFFSET ?",
        (limit, offset),
    ).fetchall()
    items = []
    for row in rows:
        item = row_to_item(row)
        items.append({**asdict(item), "url": str(request.url_for("item", item_id=item.item_id))})

    has_next_page = len(rows) == limit and database.execute(
        "SELECT 1 FROM items LIMIT 1 OFFSET ?", (offset + limit,)
    ).fetchone() is not None
    next_url = None
    if has_next_page:
        next_url = str(request.url.replace(query=urlencode({"limit": limit, "offset": offset + limit})))

    payload = {"items": items, "next": next_url}
    return JSONResponse(payload, headers={"etag": etag_for(payload)})


async def get_item(request: Request) -> JSONResponse:
    item_id = request.path_params["item_id"]
    row = database.execute("SELECT item_id, name FROM items WHERE item_id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="item not found")
    item = row_to_item(row)
    return JSONResponse({**asdict(item), "url": str(request.url_for("item", item_id=item.item_id))})


app = Starlette(
    routes=[
        Route("/items", list_items),
        Route("/items/{item_id:int}", get_item, name="item"),
    ]
)


async def run_request(path: str) -> tuple[int, bytes, dict[str, str]]:
    messages: list[dict[str, Any]] = []
    path_only, _, query = path.partition("?")

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": [(b"host", b"testserver")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "extensions": {},
        "state": {},
    }
    await app(scope, receive, send)
    response_start = messages[0]
    response_body = b"".join(message.get("body", b"") for message in messages[1:])
    response_headers = {
        key.decode("latin-1"): value.decode("latin-1")
        for key, value in response_start.get("headers", [])
    }
    return response_start["status"], response_body, response_headers


async def run_example() -> None:
    status, body, headers = await run_request("/items?limit=1&offset=0")
    print(f"page status={status}")
    print(f"page etag={headers['etag']}")
    print(f"page body={body.decode('utf-8')}")

    status, body, _ = await run_request("/items/2")
    print(f"detail status={status}")
    print(f"detail body={body.decode('utf-8')}")

    status, body, _ = await run_request("/items/99")
    print(f"missing status={status}")
    print(f"missing body={body.decode('utf-8')}")

    status, body, _ = await run_request("/items?limit=oops")
    print(f"bad-limit status={status}")
    print(f"bad-limit body={body.decode('utf-8')}")


if __name__ == "__main__":
    asyncio.run(run_example())

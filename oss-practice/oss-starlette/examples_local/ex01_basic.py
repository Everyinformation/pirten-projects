"""最基本的 Starlette 路由和 JSON 响应示例。"""

from __future__ import annotations

import asyncio
import sys
import types
from pathlib import Path
from typing import Any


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
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def homepage(request: Request) -> JSONResponse:
    return JSONResponse({"hello": "world"})


app = Starlette(routes=[Route("/", endpoint=homepage)])


async def run_example() -> None:
    messages: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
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
    print(f"status={response_start['status']}")
    print(f"body={response_body.decode('utf-8')}")


if __name__ == "__main__":
    asyncio.run(run_example())

"""空输入、特殊字符和无效路径参数的边界情况示例。"""

from __future__ import annotations

import asyncio
import json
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
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def item_detail(request: Request) -> JSONResponse:
    return JSONResponse(
        {
            "item_id": request.path_params["item_id"],
            "tags": request.query_params.getlist("tag"),
            "empty": request.query_params.get("empty"),
        }
    )


async def json_echo(request: Request) -> JSONResponse:
    try:
        payload = await request.json()
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="JSON body is empty or invalid") from exc
    return JSONResponse(payload)


app = Starlette(
    routes=[
        Route("/items/{item_id:int}", endpoint=item_detail),
        Route("/echo", endpoint=json_echo, methods=["POST"]),
    ]
)


async def run_request(
    method: str,
    path: str,
    query_string: bytes = b"",
    body: bytes = b"",
) -> tuple[int, bytes]:
    messages: list[dict[str, Any]] = []
    request_sent = False

    async def receive() -> dict[str, Any]:
        nonlocal request_sent
        if request_sent:
            return {"type": "http.disconnect"}
        request_sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("utf-8"),
        "query_string": query_string,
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
    return response_start["status"], response_body


async def run_example() -> None:
    status, body = await run_request("GET", "/items/7", b"tag=a&tag=%E9%9B%AA&empty=")
    print(f"special status={status}")
    print(f"special body={body.decode('utf-8')}")

    status, body = await run_request("POST", "/echo")
    print(f"empty-json status={status}")
    print(f"empty-json body={body.decode('utf-8')}")

    status, body = await run_request("GET", "/items/not-an-integer")
    print(f"invalid-path status={status}")
    print(f"invalid-path body={body.decode('utf-8')}")


if __name__ == "__main__":
    asyncio.run(run_example())

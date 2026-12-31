"""路径参数、查询参数和 HTTP 方法限制示例。"""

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


async def user_detail(request: Request) -> JSONResponse:
    user_id = request.path_params["user_id"]
    return JSONResponse(
        {
            "user_id": user_id,
            "q": request.query_params.get("q"),
            "self_url": str(request.url_for("user-detail", user_id=user_id)),
        }
    )


app = Starlette(
    routes=[
        Route(
            "/users/{user_id:int}",
            endpoint=user_detail,
            methods=["GET"],
            name="user-detail",
        )
    ]
)


async def run_request(method: str, path: str, query_string: bytes = b"") -> tuple[int, bytes, dict[str, str]]:
    messages: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path,
        "raw_path": path.encode("ascii"),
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
    response_headers = {
        key.decode("latin-1"): value.decode("latin-1")
        for key, value in response_start.get("headers", [])
    }
    return response_start["status"], response_body, response_headers


async def run_example() -> None:
    status, body, _ = await run_request("GET", "/users/42", b"q=learn")
    print(f"GET status={status}")
    print(f"GET body={body.decode('utf-8')}")

    status, body, headers = await run_request("POST", "/users/42")
    print(f"POST status={status}")
    print(f"POST body={body.decode('utf-8')}")
    print(f"POST allow={headers['allow']}")


if __name__ == "__main__":
    asyncio.run(run_example())

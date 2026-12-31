"""演示 Router、Middleware、GZip、CORS 和 WebSocket 的不常用选项。"""

from __future__ import annotations

import asyncio
import gzip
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

from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse
from starlette.routing import Route, Router, WebSocketRoute
from starlette.websockets import WebSocket


async def hello(request: Request) -> PlainTextResponse:
    response = PlainTextResponse("Hello, options!")
    response.set_cookie(
        "demo",
        "yes",
        max_age=60,
        domain="example.test",
        secure=True,
        httponly=True,
        samesite="strict",
    )
    return response


async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept(subprotocol="chat", headers=[(b"x-mode", b"demo")])
    await websocket.close(code=1000, reason="done")


app = Router(
    routes=[
        Route("/hello", hello, include_in_schema=False),
        WebSocketRoute("/ws", websocket_endpoint),
    ],
    redirect_slashes=False,
    middleware=[
        Middleware(
            GZipMiddleware,
            minimum_size=1,
            compresslevel=1,
            exclude_content_types=(),
        ),
        Middleware(
            CORSMiddleware,
            allow_origins=["https://client.example"],
            allow_methods=["GET"],
            allow_headers=["x-demo"],
            allow_credentials=True,
            expose_headers=["x-demo-response"],
            max_age=60,
        ),
    ],
)


async def run_http(
    method: str,
    path: str,
    headers: list[tuple[bytes, bytes]] | None = None,
) -> tuple[int, bytes, dict[str, str]]:
    messages: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    path_only, _, query_string = path.partition("?")
    scope: dict[str, Any] = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": path_only,
        "raw_path": path_only.encode("ascii"),
        "query_string": query_string.encode("ascii"),
        "root_path": "",
        "headers": [(b"host", b"testserver"), *(headers or [])],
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


async def run_websocket() -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []

    async def receive() -> dict[str, Any]:
        return {"type": "websocket.connect"}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "websocket",
        "path": "/ws",
        "raw_path": b"/ws",
        "root_path": "",
        "scheme": "ws",
        "query_string": b"",
        "headers": [(b"host", b"testserver")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "subprotocols": ["chat"],
        "extensions": {},
        "state": {},
    }
    await app(scope, receive, send)
    return messages


async def run_example() -> None:
    status, body, headers = await run_http(
        "GET",
        "/hello",
        headers=[(b"accept-encoding", b"gzip"), (b"origin", b"https://client.example")],
    )
    print(f"gzip status={status}")
    print(f"gzip encoding={headers['content-encoding']}")
    print(f"gzip body={gzip.decompress(body).decode('utf-8')}")
    print(f"cors origin={headers['access-control-allow-origin']}")
    print(f"cookie={headers['set-cookie']}")

    status, body, _ = await run_http("GET", "/hello/")
    print(f"no-slash-redirect status={status}")
    print(f"no-slash-redirect body={body.decode('utf-8')}")

    status, body, headers = await run_http(
        "OPTIONS",
        "/hello",
        headers=[
            (b"origin", b"https://client.example"),
            (b"access-control-request-method", b"GET"),
            (b"access-control-request-headers", b"x-demo"),
        ],
    )
    print(f"preflight status={status}")
    print(f"preflight max-age={headers['access-control-max-age']}")
    print(f"preflight credentials={headers['access-control-allow-credentials']}")
    print(f"preflight body={body.decode('utf-8')}")

    websocket_messages = await run_websocket()
    accepted = websocket_messages[0]
    closed = websocket_messages[1]
    print(f"websocket subprotocol={accepted['subprotocol']}")
    print(f"websocket header={accepted['headers'][0][0].decode()}:{accepted['headers'][0][1].decode()}")
    print(f"websocket close={closed['code']}:{closed['reason']}")


if __name__ == "__main__":
    asyncio.run(run_example())

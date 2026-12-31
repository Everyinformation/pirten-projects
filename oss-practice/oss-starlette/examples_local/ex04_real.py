"""一个包含校验、CORS、异常处理和后台审计的小型任务 API。"""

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
from starlette.background import BackgroundTask
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


tasks: dict[int, dict[str, Any]] = {}
audit_log: list[str] = []
next_task_id = 1


async def record_audit(task_id: int) -> None:
    audit_log.append(f"created:{task_id}")


async def health(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "task_count": len(tasks)})


async def create_task(request: Request) -> JSONResponse:
    global next_task_id

    try:
        data = await request.json()
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail="Request body must be valid JSON") from exc

    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str) or not title.strip():
        raise HTTPException(status_code=400, detail="title is required")

    task = {"id": next_task_id, "title": title.strip(), "done": False}
    tasks[next_task_id] = task
    task_id = next_task_id
    next_task_id += 1
    return JSONResponse(task, status_code=201, background=BackgroundTask(record_audit, task_id))


async def get_task(request: Request) -> JSONResponse:
    task_id = request.path_params["task_id"]
    task = tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return JSONResponse(task)


async def http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code, headers=exc.headers)


app = Starlette(
    routes=[
        Route("/health", endpoint=health),
        Route("/tasks", endpoint=create_task, methods=["POST"]),
        Route("/tasks/{task_id:int}", endpoint=get_task, methods=["GET"]),
    ],
    middleware=[
        Middleware(
            CORSMiddleware,
            allow_origins=["https://example.test"],
            allow_methods=["GET", "POST"],
            allow_headers=["content-type"],
        )
    ],
    exception_handlers={HTTPException: http_error},
)


async def run_request(
    method: str,
    path: str,
    body: bytes = b"",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> tuple[int, bytes, dict[str, str]]:
    messages: list[dict[str, Any]] = []
    request_sent = False
    request_headers = [(b"host", b"testserver"), *(headers or [])]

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
        "raw_path": path.encode("ascii"),
        "query_string": b"",
        "root_path": "",
        "headers": request_headers,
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
    status, body, headers = await run_request(
        "POST",
        "/tasks",
        body=b'{"title":"Write Starlette notes"}',
        headers=[(b"content-type", b"application/json"), (b"origin", b"https://example.test")],
    )
    print(f"create status={status}")
    print(f"create cors={headers['access-control-allow-origin']}")
    print(f"create body={body.decode('utf-8')}")

    status, body, _ = await run_request("GET", "/tasks/1")
    print(f"get status={status}")
    print(f"get body={body.decode('utf-8')}")

    status, body, _ = await run_request("POST", "/tasks", body=b"{}")
    print(f"invalid status={status}")
    print(f"invalid body={body.decode('utf-8')}")

    print(f"audit={audit_log}")


if __name__ == "__main__":
    asyncio.run(run_example())

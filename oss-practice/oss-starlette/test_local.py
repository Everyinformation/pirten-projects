"""Local unittest coverage for the main Starlette APIs."""

from __future__ import annotations

import gzip
import importlib
import json
import sys
import types
import unittest
from pathlib import Path
from typing import Any


project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))
if not (project_root / "starlette" / "_version.py").exists():
    version_module = types.ModuleType("starlette._version")
    version_module.__version__ = "0.0.0-local"
    sys.modules["starlette._version"] = version_module

from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.config import Config
from starlette.datastructures import Headers, QueryParams
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response, StreamingResponse
from starlette.routing import NoMatchFound, Route, WebSocketRoute
from starlette.websockets import WebSocket


async def invoke_http(
    app: Any,
    method: str = "GET",
    path: str = "/",
    query_string: bytes = b"",
    body: bytes = b"",
    headers: list[tuple[bytes, bytes]] | None = None,
) -> tuple[dict[str, Any], bytes, list[dict[str, Any]]]:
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
        "headers": [(b"host", b"testserver"), *(headers or [])],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "extensions": {},
        "state": {},
        "asgi": {"spec_version": "2.4"},
    }
    await app(scope, receive, send)

    response_start = next(message for message in messages if message["type"] == "http.response.start")
    response_body = b"".join(
        message.get("body", b"") for message in messages if message["type"] == "http.response.body"
    )
    return response_start, response_body, messages


async def invoke_websocket(app: Any, path: str = "/ws") -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = []
    incoming = [
        {"type": "websocket.connect"},
        {"type": "websocket.receive", "text": "hello"},
    ]

    async def receive() -> dict[str, Any]:
        if incoming:
            return incoming.pop(0)
        return {"type": "websocket.disconnect", "code": 1000}

    async def send(message: dict[str, Any]) -> None:
        messages.append(message)

    scope: dict[str, Any] = {
        "type": "websocket",
        "path": path,
        "raw_path": path.encode("ascii"),
        "root_path": "",
        "scheme": "ws",
        "query_string": b"",
        "headers": [(b"host", b"testserver")],
        "client": ("testclient", 50000),
        "server": ("testserver", 80),
        "subprotocols": [],
        "extensions": {},
        "state": {},
    }
    await app(scope, receive, send)
    return messages


def response_headers(response_start: dict[str, Any]) -> dict[str, str]:
    return {
        key.decode("latin-1"): value.decode("latin-1")
        for key, value in response_start.get("headers", [])
    }


class StarletteLocalTests(unittest.IsolatedAsyncioTestCase):
    async def test_basic_route_and_json_response(self) -> None:
        async def homepage(request: Request) -> JSONResponse:
            return JSONResponse({"hello": "world"})

        app = Starlette(routes=[Route("/", homepage)])
        response, body, _ = await invoke_http(app)

        self.assertEqual(response["status"], 200)
        self.assertEqual(json.loads(body), {"hello": "world"})

    async def test_ex05_composed_sqlite_pagination_and_errors(self) -> None:
        example = importlib.import_module("examples_local.ex05_compose")

        status, body, headers = await example.run_request("/items?limit=1&offset=0")
        payload = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual(payload["items"][0]["name"], "Ada")
        self.assertEqual(payload["next"], "http://testserver/items?limit=1&offset=1")
        self.assertEqual(headers["etag"], example.etag_for(payload))

        status, body, _ = await example.run_request("/items/2")
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["name"], "Grace")

        status, body, _ = await example.run_request("/items/99")
        self.assertEqual(status, 404)
        self.assertEqual(body, b"item not found")

        status, body, _ = await example.run_request("/items?limit=oops")
        self.assertEqual(status, 400)
        self.assertEqual(body, b"limit must be an integer")

    async def test_ex06_composed_http_options(self) -> None:
        example = importlib.import_module("examples_local.ex06_options")

        status, body, headers = await example.run_http(
            "GET",
            "/hello",
            headers=[(b"accept-encoding", b"gzip"), (b"origin", b"https://client.example")],
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-encoding"], "gzip")
        self.assertEqual(gzip.decompress(body), b"Hello, options!")
        self.assertEqual(headers["access-control-allow-origin"], "https://client.example")
        self.assertIn("Max-Age=60", headers["set-cookie"])

        status, body, _ = await example.run_http("GET", "/hello/")
        self.assertEqual(status, 404)
        self.assertEqual(body, b"Not Found")

        status, body, headers = await example.run_http(
            "OPTIONS",
            "/hello",
            headers=[
                (b"origin", b"https://client.example"),
                (b"access-control-request-method", b"GET"),
                (b"access-control-request-headers", b"x-demo"),
            ],
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, b"OK")
        self.assertEqual(headers["access-control-max-age"], "60")
        self.assertEqual(headers["access-control-allow-credentials"], "true")

    async def test_ex06_composed_websocket_options(self) -> None:
        example = importlib.import_module("examples_local.ex06_options")

        messages = await example.run_websocket()
        self.assertEqual(messages[0]["subprotocol"], "chat")
        self.assertEqual(messages[0]["headers"], [(b"x-mode", b"demo")])
        self.assertEqual(messages[1], {"type": "websocket.close", "code": 1000, "reason": "done"})

    async def test_empty_and_none_response_content(self) -> None:
        empty_response = Response(None)
        self.assertEqual(empty_response.body, b"")
        self.assertEqual(empty_response.headers["content-length"], "0")

        json_none_response = JSONResponse(None)
        self.assertEqual(json_none_response.body, b"null")

        no_content_response = Response("ignored", status_code=204)
        self.assertNotIn("content-length", no_content_response.headers)

    async def test_json_response_rejects_non_finite_numbers(self) -> None:
        with self.assertRaises(ValueError):
            JSONResponse({"value": float("nan")})
        with self.assertRaises(ValueError):
            JSONResponse({"value": float("inf")})

    async def test_empty_query_values_and_case_insensitive_headers(self) -> None:
        query_params = QueryParams("tag=&tag=%E9%9B%AA")
        self.assertEqual(query_params.getlist("tag"), ["", "雪"])
        self.assertEqual(QueryParams("").get("missing"), None)

        headers = Headers({"X-Request-ID": "abc"})
        self.assertEqual(headers["x-request-id"], "abc")
        self.assertEqual(headers.get("X-REQUEST-ID"), "abc")

    async def test_negative_integer_path_parameter_is_rejected(self) -> None:
        async def item(request: Request) -> JSONResponse:
            return JSONResponse({"id": request.path_params["item_id"]})

        route = Route("/items/{item_id:int}", item, name="item")
        with self.assertRaises(AssertionError):
            route.url_path_for("item", item_id=-1)

    async def test_empty_json_request_can_return_bad_request(self) -> None:
        async def parse_json(request: Request) -> JSONResponse:
            try:
                await request.json()
            except json.JSONDecodeError:
                return JSONResponse({"detail": "invalid JSON"}, status_code=400)
            return JSONResponse({"detail": "unexpected"})

        app = Starlette(routes=[Route("/parse", parse_json, methods=["POST"])])
        response, body, _ = await invoke_http(app, method="POST", path="/parse", body=b"")

        self.assertEqual(response["status"], 400)
        self.assertEqual(json.loads(body), {"detail": "invalid JSON"})

    async def test_malformed_json_request_can_return_bad_request(self) -> None:
        async def parse_json(request: Request) -> JSONResponse:
            try:
                await request.json()
            except json.JSONDecodeError:
                return JSONResponse({"detail": "invalid JSON"}, status_code=400)
            return JSONResponse({"detail": "unexpected"})

        app = Starlette(routes=[Route("/parse", parse_json, methods=["POST"])])
        response, body, _ = await invoke_http(app, method="POST", path="/parse", body=b"{")

        self.assertEqual(response["status"], 400)
        self.assertEqual(json.loads(body), {"detail": "invalid JSON"})

    async def test_unknown_route_name_raises_no_match_found(self) -> None:
        async def homepage(request: Request) -> JSONResponse:
            return JSONResponse({"ok": True})

        app = Starlette(routes=[Route("/", homepage, name="home")])
        with self.assertRaises(NoMatchFound):
            app.url_path_for("missing")

    async def test_invalid_route_definition_raises_assertion(self) -> None:
        async def homepage(request: Request) -> JSONResponse:
            return JSONResponse({"ok": True})

        with self.assertRaises(AssertionError):
            Route("missing-leading-slash", homepage)

    async def test_non_serializable_json_response_raises_type_error(self) -> None:
        with self.assertRaises(TypeError):
            JSONResponse({"value": object()})

    async def test_invalid_cookie_attribute_raises_assertion(self) -> None:
        response = Response("ok")
        with self.assertRaises(AssertionError):
            response.set_cookie("session", "abc", samesite="invalid")  # type: ignore[arg-type]

    async def test_url_for_without_router_raises_runtime_error(self) -> None:
        request = Request({"type": "http", "path": "/", "headers": [], "query_string": b""})
        with self.assertRaises(RuntimeError):
            request.url_for("missing")

    async def test_config_missing_key_raises_key_error(self) -> None:
        config = Config(environ={})
        with self.assertRaises(KeyError):
            config("MISSING_SETTING")

    async def test_websocket_receive_before_connect_raises_runtime_error(self) -> None:
        async def receive() -> dict[str, Any]:
            return {"type": "websocket.receive", "text": "unexpected"}

        async def send(message: dict[str, Any]) -> None:
            pass

        websocket = WebSocket(
            {
                "type": "websocket",
                "path": "/ws",
                "headers": [],
                "query_string": b"",
            },
            receive,
            send,
        )
        with self.assertRaises(RuntimeError):
            await websocket.receive()

    async def test_zero_body_limit_rejects_content_length(self) -> None:
        async def homepage(request: Request) -> JSONResponse:
            return JSONResponse({"ok": True})

        app = Starlette(routes=[Route("/", homepage)], max_body_size=0)
        response, body, _ = await invoke_http(
            app,
            method="POST",
            body=b"x",
            headers=[(b"content-length", b"1")],
        )

        self.assertEqual(response["status"], 413)
        self.assertEqual(body, b"Content Too Large")

    async def test_request_properties_and_reverse_url(self) -> None:
        async def item(request: Request) -> JSONResponse:
            item_id = request.path_params["item_id"]
            return JSONResponse(
                {
                    "method": request.method,
                    "item_id": item_id,
                    "tags": request.query_params.getlist("tag"),
                    "cookie": request.cookies["session"],
                    "url": str(request.url_for("item", item_id=item_id)),
                }
            )

        app = Starlette(routes=[Route("/items/{item_id:int}", item, name="item")])
        _, body, _ = await invoke_http(
            app,
            path="/items/7",
            query_string=b"tag=a&tag=b",
            headers=[(b"cookie", b"session=abc")],
        )

        self.assertEqual(
            json.loads(body),
            {
                "method": "GET",
                "item_id": 7,
                "tags": ["a", "b"],
                "cookie": "abc",
                "url": "http://testserver/items/7",
            },
        )

    async def test_invalid_path_converter_returns_not_found(self) -> None:
        async def item(request: Request) -> JSONResponse:
            return JSONResponse({"id": request.path_params["item_id"]})

        app = Starlette(routes=[Route("/items/{item_id:int}", item)])
        response, body, _ = await invoke_http(app, path="/items/not-an-integer")

        self.assertEqual(response["status"], 404)
        self.assertEqual(body, b"Not Found")

    async def test_method_not_allowed_includes_allow_header(self) -> None:
        async def homepage(request: Request) -> Response:
            return PlainTextResponse("ok")

        app = Starlette(routes=[Route("/", homepage, methods=["GET"])])
        response, body, _ = await invoke_http(app, method="POST")

        self.assertEqual(response["status"], 405)
        self.assertEqual(body, b"Method Not Allowed")
        self.assertEqual(response_headers(response)["allow"], "GET, HEAD")

    async def test_custom_http_exception_handler(self) -> None:
        async def fail(request: Request) -> Response:
            raise HTTPException(status_code=418, detail="teapot")

        async def handler(request: Request, exc: Exception) -> JSONResponse:
            assert isinstance(exc, HTTPException)
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

        app = Starlette(routes=[Route("/fail", fail)], exception_handlers={HTTPException: handler})
        response, body, _ = await invoke_http(app, path="/fail")

        self.assertEqual(response["status"], 418)
        self.assertEqual(json.loads(body), {"detail": "teapot"})

    async def test_response_headers_and_cookie(self) -> None:
        async def cookie_response(request: Request) -> Response:
            response = Response("ok", media_type="text/plain")
            response.set_cookie("session", "abc", httponly=True)
            return response

        app = Starlette(routes=[Route("/cookie", cookie_response)])
        response, body, _ = await invoke_http(app, path="/cookie")
        headers = response_headers(response)

        self.assertEqual(response["status"], 200)
        self.assertEqual(body, b"ok")
        self.assertEqual(headers["content-length"], "2")
        self.assertEqual(headers["content-type"], "text/plain; charset=utf-8")
        self.assertIn("session=abc", headers["set-cookie"])
        self.assertIn("httponly", headers["set-cookie"].lower())

    async def test_streaming_response_sends_chunks(self) -> None:
        async def chunks() -> Any:
            yield "a"
            yield b"b"

        async def stream(request: Request) -> StreamingResponse:
            return StreamingResponse(chunks(), media_type="text/plain")

        app = Starlette(routes=[Route("/stream", stream)])
        response, body, messages = await invoke_http(app, path="/stream")

        self.assertEqual(response["status"], 200)
        self.assertEqual(body, b"ab")
        body_messages = [message for message in messages if message["type"] == "http.response.body"]
        self.assertEqual([message["more_body"] for message in body_messages], [True, True, False])

    async def test_async_background_task_runs_after_response(self) -> None:
        events: list[str] = []

        async def mark_done() -> None:
            events.append("done")

        async def endpoint(request: Request) -> Response:
            return Response("ok", background=BackgroundTask(mark_done))

        app = Starlette(routes=[Route("/background", endpoint)])
        _, body, _ = await invoke_http(app, path="/background")

        self.assertEqual(body, b"ok")
        self.assertEqual(events, ["done"])

    async def test_websocket_route_accepts_and_echoes_text(self) -> None:
        async def websocket_endpoint(websocket: WebSocket) -> None:
            await websocket.accept()
            message = await websocket.receive_text()
            await websocket.send_text(message.upper())
            await websocket.close()

        app = Starlette(routes=[WebSocketRoute("/ws", websocket_endpoint)])
        messages = await invoke_websocket(app)

        self.assertEqual(messages[0]["type"], "websocket.accept")
        self.assertEqual(messages[1], {"type": "websocket.send", "text": "HELLO"})
        self.assertEqual(messages[2]["type"], "websocket.close")


if __name__ == "__main__":
    unittest.main(verbosity=2)

import json
import unittest
from contextlib import redirect_stdout
from io import StringIO

import httpx
from examples_local import ex05_compose, ex06_options


class TestSyncClient(unittest.TestCase):
    def test_get_with_mock_transport(self) -> None:
        seen: dict[str, str] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["method"] = request.method
            seen["url"] = str(request.url)
            return httpx.Response(200, json={"ok": True})

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            response = client.get("https://example.test/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"ok": True})
        self.assertEqual(seen, {"method": "GET", "url": "https://example.test/health"})

    def test_post_merges_client_configuration_and_encodes_json(self) -> None:
        seen: dict[str, object] = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen.update(
                url=str(request.url),
                header=request.headers["X-App"],
                body=json.loads(request.content),
            )
            return httpx.Response(201, json={"created": True})

        with httpx.Client(
            transport=httpx.MockTransport(handler),
            base_url="https://example.test/api/",
            params={"source": "test"},
            headers={"X-App": "local"},
        ) as client:
            response = client.post(
                "items",
                params={"page": 2},
                json={"name": "demo"},
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(seen["url"], "https://example.test/api/items?source=test&page=2")
        self.assertEqual(seen["header"], "local")
        self.assertEqual(seen["body"], {"name": "demo"})


class TestCoreModels(unittest.TestCase):
    def test_response_status_helpers_and_raise_for_status(self) -> None:
        request = httpx.Request("GET", "https://example.test/missing")
        response = httpx.Response(404, request=request, text="missing")

        self.assertTrue(response.is_client_error)
        self.assertTrue(response.is_error)
        self.assertFalse(response.is_success)
        self.assertEqual(response.text, "missing")

        with self.assertRaises(httpx.HTTPStatusError) as context:
            response.raise_for_status()

        self.assertIs(context.exception.request, request)
        self.assertIs(context.exception.response, response)

    def test_headers_cookies_and_query_params(self) -> None:
        headers = httpx.Headers([("X-Test", "one"), ("x-test", "two")])
        self.assertEqual(headers["X-TEST"], "one, two")
        self.assertEqual(headers.get_list("x-test"), ["one", "two"])

        cookies = httpx.Cookies()
        cookies.set("session", "local")
        self.assertEqual(cookies["session"], "local")
        cookies.delete("session")
        self.assertNotIn("session", cookies)

        params = httpx.QueryParams([("tag", "one"), ("tag", "two")])
        self.assertEqual(params.get_list("tag"), ["one", "two"])
        self.assertEqual(str(params.add("page", 2)), "tag=one&tag=two&page=2")

    def test_url_and_invalid_configuration(self) -> None:
        url = httpx.URL(
            "https://example.test/search",
            params={"q": "a b", "tag": "中国"},
        )
        self.assertEqual(
            str(url),
            "https://example.test/search?q=a+b&tag=%E4%B8%AD%E5%9B%BD",
        )

        with self.assertRaises(httpx.InvalidURL):
            httpx.URL("https://example.test:bad")
        with self.assertRaises(ValueError):
            httpx.Timeout()


class TestBoundaryCases(unittest.TestCase):
    def test_empty_request_and_response(self) -> None:
        request = httpx.Request("POST", "https://example.test/empty")
        response = httpx.Response(204, content=b"")

        self.assertEqual(request.content, b"")
        self.assertEqual(response.content, b"")
        self.assertEqual(response.text, "")

    def test_none_and_empty_query_values(self) -> None:
        empty = httpx.QueryParams("")
        params = httpx.QueryParams({"none": None, "false": False, "zero": 0})

        self.assertEqual(list(empty.multi_items()), [])
        self.assertEqual(str(params), "none=&false=false&zero=0")

    def test_missing_headers_and_cookies_return_defaults(self) -> None:
        headers = httpx.Headers()
        cookies = httpx.Cookies()

        self.assertEqual(headers.get("X-Missing"), None)
        self.assertEqual(cookies.get("missing", "fallback"), "fallback")

    def test_none_timeout_disables_all_timeout_phases(self) -> None:
        timeout = httpx.Timeout(None)

        self.assertEqual(
            timeout.as_dict(),
            {"connect": None, "read": None, "write": None, "pool": None},
        )

    def test_url_length_limit_rejects_extreme_input(self) -> None:
        with self.assertRaises(httpx.InvalidURL):
            httpx.URL("x" * 65_537)


class TestErrorPaths(unittest.TestCase):
    def test_request_content_requires_read_for_streaming_body(self) -> None:
        request = httpx.Request(
            "POST",
            "https://example.test/upload",
            content=iter([b"payload"]),
        )

        with self.assertRaises(httpx.RequestNotRead):
            _ = request.content

        self.assertEqual(request.read(), b"payload")

    def test_response_content_requires_read_for_streaming_body(self) -> None:
        response = httpx.Response(200, stream=httpx.ByteStream(b"payload"))

        with self.assertRaises(httpx.ResponseNotRead):
            _ = response.content

        self.assertEqual(response.read(), b"payload")

    def test_consumed_and_closed_response_streams_raise(self) -> None:
        consumed = httpx.Response(200, stream=httpx.ByteStream(b"payload"))
        self.assertEqual(list(consumed.iter_raw()), [b"payload"])
        with self.assertRaises(httpx.StreamConsumed):
            list(consumed.iter_raw())

        closed = httpx.Response(200, stream=httpx.ByteStream(b"payload"))
        closed.close()
        with self.assertRaises(httpx.StreamClosed):
            list(closed.iter_raw())

    def test_closed_client_rejects_new_requests(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={"ok": True})
            )
        )
        client.close()

        with self.assertRaises(RuntimeError):
            client.get("https://example.test/closed")

    def test_query_params_are_immutable(self) -> None:
        params = httpx.QueryParams({"page": 1})

        with self.assertRaises(RuntimeError):
            params.update({"page": 2})
        with self.assertRaises(RuntimeError):
            params["page"] = "2"

    def test_proxy_rejects_unknown_scheme(self) -> None:
        with self.assertRaises(ValueError):
            httpx.Proxy("ftp://proxy.example.test")


class TestParameterizedCases(unittest.TestCase):
    def test_status_code_categories(self) -> None:
        properties = (
            "is_informational",
            "is_success",
            "is_redirect",
            "is_client_error",
            "is_server_error",
            "is_error",
        )
        cases = (
            (100, {"is_informational"}),
            (199, {"is_informational"}),
            (200, {"is_success"}),
            (299, {"is_success"}),
            (300, {"is_redirect"}),
            (399, {"is_redirect"}),
            (400, {"is_client_error", "is_error"}),
            (499, {"is_client_error", "is_error"}),
            (500, {"is_server_error", "is_error"}),
            (599, {"is_server_error", "is_error"}),
            (600, set()),
        )

        for status_code, expected_properties in cases:
            with self.subTest(status_code=status_code):
                response = httpx.Response(status_code)
                for property_name in properties:
                    self.assertEqual(
                        getattr(response, property_name),
                        property_name in expected_properties,
                    )

    def test_http_method_variants(self) -> None:
        methods = ("GET", "OPTIONS", "HEAD", "POST", "PUT", "PATCH", "DELETE")
        seen: list[str] = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append(request.method)
            return httpx.Response(200)

        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            for method in methods:
                with self.subTest(method=method):
                    response = client.request(method, "https://example.test/method")
                    self.assertEqual(response.status_code, 200)

        self.assertEqual(seen, list(methods))

    def test_query_parameter_input_variants(self) -> None:
        cases = (
            ("empty", "", ""),
            ("string", "a=1&a=2", "a=1&a=2"),
            ("bytes", b"a=1&b=2", "a=1&b=2"),
            ("mapping", {"flag": True, "empty": None}, "flag=true&empty="),
            ("pairs", [("a", "1"), ("a", "2")], "a=1&a=2"),
        )

        for name, value, expected in cases:
            with self.subTest(case=name):
                self.assertEqual(str(httpx.QueryParams(value)), expected)

    def test_request_body_input_variants(self) -> None:
        cases = (
            ("content", {"content": "hello"}, b"hello"),
            (
                "form",
                {"data": {"name": "alice", "active": True}},
                b"name=alice&active=true",
            ),
            ("json", {"json": {"ok": True}}, b'{"ok":true}'),
        )

        for name, kwargs, expected in cases:
            with self.subTest(case=name):
                request = httpx.Request("POST", "https://example.test/body", **kwargs)
                self.assertEqual(request.content, expected)


class TestAsyncClient(unittest.IsolatedAsyncioTestCase):
    async def test_async_get_with_mock_transport(self) -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"method": request.method})

        transport = httpx.MockTransport(handler)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="https://example.test/",
        ) as client:
            response = await client.get("status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"method": "GET"})
        self.assertEqual(str(response.url), "https://example.test/status")


class TestLocalExamples(unittest.TestCase):
    def test_ex05_handler_and_csv_export(self) -> None:
        request = httpx.Request("GET", "https://api.example.test/v1/tasks")
        response = ex05_compose.handle_request(request)
        tasks = [ex05_compose.Task(**item) for item in response.json()["items"]]

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(tasks), 2)
        self.assertEqual(
            ex05_compose.to_csv(tasks),
            "task_id,title,status\n1,backup,open\n2,report,done\n",
        )

    def test_ex06_options_main_reports_routes_and_hooks(self) -> None:
        output = StringIO()
        with redirect_stdout(output):
            ex06_options.main()

        self.assertEqual(
            output.getvalue(),
            """default route: {'route': 'default', 'trace_id': 'primary'}
mounted text: café
trace IDs: ['primary', 'mounted']
events: ['request:GET:https://normal.example.test/ping', 'response:200:https://normal.example.test/ping', 'request:GET:https://special.example.test/message', 'response:200:https://special.example.test/message']
""",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

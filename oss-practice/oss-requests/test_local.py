"""Requests 核心 API 的离线测试。运行 python3 -B -m unittest -v test_local。"""

import json
import sys
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import requests

if Path(requests.__file__).resolve() != SRC / "requests" / "__init__.py":
    raise ImportError("测试必须使用本项目的 src/requests")

# 两个示例都会修改 sys.path，导入后恢复测试原有的搜索路径。
with patch.object(sys, "path", [str(SRC.parent), *sys.path]):
    from examples_local import ex05_compose, ex06_options

URL = "https://example.invalid/items"


class MemoryAdapter(requests.adapters.BaseAdapter):
    """只替换传输层，保留 Requests 的请求准备、重定向和响应解析流程。"""

    def send(self, request, **kwargs):
        response = requests.Response()
        response.request = request
        response.url = request.url
        response.headers["Content-Type"] = "application/json; charset=utf-8"
        response.encoding = "utf-8"
        if request.path_url == "/redirect":
            response.status_code = 302
            response.headers["Location"] = "/items"
            response.raw = BytesIO()
        elif request.path_url == "/missing":
            response.status_code = 404
            response.raw = BytesIO(b'{"error":"not found"}')
        else:
            response.status_code = 200
            response.raw = BytesIO('{"item":"铅笔"}'.encode("utf-8"))
        return response

    def close(self):
        pass


class TestRequests(unittest.TestCase):
    def setUp(self):
        self.session = requests.Session()
        self.addCleanup(self.session.close)
        self.session.trust_env = False
        self.session.mount("http://", MemoryAdapter())
        self.session.mount("https://", MemoryAdapter())

    def test_get_query_params(self):
        # 顶层函数创建临时会话时也使用离线适配器。
        with patch.object(requests.sessions, "Session", return_value=self.session):
            response = requests.get(URL, params={"q": "red pen", "page": 2})
        self.assertEqual(response.request.method, "GET")
        self.assertEqual(response.url, URL + "?q=red+pen&page=2")
        self.assertEqual(response.status_code, requests.codes.ok)

    def test_empty_params_preserve_existing_query(self):
        url = URL + "?page=1"
        for params in (None, {}, [], {"q": None}):
            with self.subTest(params=params):
                prepared = requests.Request("GET", url, params=params).prepare()
                self.assertEqual(prepared.url, url)

    def test_query_keeps_empty_string_and_zero_but_skips_none(self):
        params = {"tag": ["", None, "C++"], "page": 0}
        prepared = requests.Request("GET", URL, params=params).prepare()
        self.assertEqual(prepared.path_url, "/items?tag=&tag=C%2B%2B&page=0")

    def test_post_json(self):
        payload = {"item": "铅笔", "count": 3}
        with patch.object(requests.sessions, "Session", return_value=self.session):
            request = requests.post(URL, json=payload).request
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.headers["Content-Type"], "application/json")
        self.assertEqual(json.loads(request.body), payload)

    def test_post_without_body(self):
        prepared = requests.Request("POST", URL, data=None, json=None).prepare()
        self.assertIsNone(prepared.body)
        self.assertEqual(prepared.headers["Content-Length"], "0")
        self.assertNotIn("Content-Type", prepared.headers)

    def test_falsey_json_values_are_serialized(self):
        for value in ({}, [], "", 0, False):
            with self.subTest(value=value):
                prepared = requests.Request("POST", URL, json=value).prepare()
                self.assertEqual(prepared.headers["Content-Type"], "application/json")
                self.assertEqual(prepared.body, json.dumps(value).encode("utf-8"))

    def test_json_rejects_nonfinite_numbers(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value):
                with self.assertRaises(requests.exceptions.InvalidJSONError):
                    requests.Request("POST", URL, json={"value": value}).prepare()

    def test_prepare_form(self):
        request = requests.Request("post", URL, data={"item": "red pen"}).prepare()
        self.assertIsInstance(request, requests.PreparedRequest)
        self.assertEqual(request.method, "POST")
        self.assertEqual(
            request.headers["content-type"], "application/x-www-form-urlencoded"
        )
        self.assertEqual(request.body, "item=red+pen")

    def test_multipart_rejects_string_form_data(self):
        files = {"file": ("items.txt", b"pencil")}
        request = requests.Request("POST", URL, data="count=1", files=files)
        with self.assertRaises(ValueError):
            request.prepare()

    def test_invalid_headers(self):
        for headers in ({"": "value"}, {"Accept": " text/plain"}, {"X-Count": 3}):
            with self.subTest(headers=headers):
                with self.assertRaises(requests.exceptions.InvalidHeader):
                    requests.Request("GET", URL, headers=headers).prepare()

    def test_unsupported_hook_event(self):
        request = requests.Request("GET", URL)
        with self.assertRaisesRegex(ValueError, "before_send"):
            request.register_hook("before_send", lambda r: r)

    def test_send_rejects_unprepared_request(self):
        with self.assertRaisesRegex(ValueError, "PreparedRequest"):
            self.session.send(requests.Request("GET", URL))

    def test_session_defaults_and_request_override(self):
        self.session.headers["Accept"] = "application/json"
        self.session.params["page"] = 1
        request = requests.Request("GET", URL, headers={"accept": "text/plain"})
        prepared = self.session.prepare_request(request)
        self.assertEqual(prepared.headers["Accept"], "text/plain")
        self.assertEqual(prepared.path_url, "/items?page=1")
        self.assertEqual(self.session.headers["Accept"], "application/json")

    def test_none_removes_session_param_for_one_request_only(self):
        self.session.params["page"] = 1
        self.assertEqual(self.session.get(URL, params={"page": None}).url, URL)
        self.assertEqual(self.session.get(URL).url, URL + "?page=1")

    def test_session_cookie(self):
        self.session.cookies.set("theme", "light", domain="example.invalid")
        response = self.session.get(URL)
        self.assertEqual(response.request.headers["Cookie"], "theme=light")

    def test_ambiguous_cookie_name_requires_path(self):
        jar = self.session.cookies
        jar.set("theme", "light", domain="example.invalid", path="/")
        jar.set("theme", "dark", domain="example.invalid", path="/items")
        with self.assertRaises(requests.cookies.CookieConflictError):
            jar.get("theme")
        self.assertEqual(jar.get("theme", path="/items"), "dark")

    def test_response_text_and_json(self):
        response = self.session.get(URL)
        self.assertTrue(response.ok)
        self.assertEqual(response.text, '{"item":"铅笔"}')
        self.assertEqual(response.json(), {"item": "铅笔"})

    def test_empty_response_body(self):
        response = requests.Response()
        response.status_code = 204
        response.raw = BytesIO()
        self.assertEqual(response.content, b"")
        self.assertEqual(response.text, "")
        with self.assertRaises(requests.JSONDecodeError):
            response.json()

    def test_malformed_json_in_successful_response(self):
        response = requests.Response()
        response.status_code = 200
        response.encoding = "utf-8"
        response.raw = BytesIO(b'{"item":')
        response.raise_for_status()
        with self.assertRaises(requests.JSONDecodeError):
            response.json()

    def test_stream_content(self):
        with self.session.get(URL, stream=True) as response:
            chunks = list(response.iter_content(chunk_size=4))
        self.assertGreater(len(chunks), 1)
        self.assertEqual(b"".join(chunks), '{"item":"铅笔"}'.encode("utf-8"))

    def test_one_byte_chunks_preserve_multibyte_characters(self):
        with self.session.get(URL, stream=True) as response:
            chunks = response.iter_content(chunk_size=1, decode_unicode=True)
            self.assertEqual("".join(chunks), '{"item":"铅笔"}')

    def test_cached_content_with_none_or_oversized_chunk(self):
        response = self.session.get(URL)
        for size in (None, sys.maxsize):
            with self.subTest(chunk_size=size):
                self.assertEqual(list(response.iter_content(size)), [response.content])

    def test_invalid_chunk_size_type(self):
        with self.session.get(URL, stream=True) as response:
            for size in ("4", 1.5):
                with self.subTest(chunk_size=size):
                    with self.assertRaises(TypeError):
                        list(response.iter_content(chunk_size=size))

    def test_consumed_stream_cannot_be_read_twice(self):
        with self.session.get(URL, stream=True) as response:
            self.assertTrue(list(response.iter_content()))
            with self.assertRaises(requests.exceptions.StreamConsumedError):
                list(response.iter_content())

    def test_follow_redirect(self):
        response = self.session.get("https://example.invalid/redirect")
        self.assertEqual([r.status_code for r in response.history], [302])
        self.assertEqual(response.url, URL)
        self.assertEqual(response.status_code, 200)

    def test_redirect_limit(self):
        url = "https://example.invalid/redirect"
        self.session.max_redirects = 0
        with self.assertRaises(requests.TooManyRedirects) as caught:
            self.session.get(url)
        self.assertEqual(caught.exception.response.status_code, 302)

        self.session.max_redirects = 1
        self.assertEqual(self.session.get(url).url, URL)

    def test_head_does_not_follow_redirect_by_default(self):
        response = self.session.head("https://example.invalid/redirect")
        self.assertTrue(response.is_redirect)
        self.assertEqual(response.next.method, "HEAD")
        self.assertEqual(response.next.url, URL)

    def test_raise_for_status(self):
        response = self.session.get("https://example.invalid/missing")
        self.assertFalse(response.ok)
        with self.assertRaises(requests.HTTPError) as caught:
            response.raise_for_status()
        self.assertIs(caught.exception.response, response)

    def test_http_error_boundaries(self):
        response = requests.Response()
        response.status_code = 399
        self.assertTrue(response.ok)
        response.raise_for_status()
        for status in (400, 499, 500, 599):
            with self.subTest(status=status):
                response.status_code = status
                self.assertFalse(response.ok)
                with self.assertRaises(requests.HTTPError):
                    response.raise_for_status()

    def test_missing_url_scheme(self):
        with self.assertRaises(requests.exceptions.MissingSchema):
            requests.Request("GET", "example.invalid/items").prepare()

    def test_invalid_host_or_port(self):
        for url in ("https:///items", "https://example.invalid:bad/items"):
            with self.subTest(url=url):
                with self.assertRaises(requests.exceptions.InvalidURL):
                    requests.Request("GET", url).prepare()

    def test_unsupported_url_scheme(self):
        with self.assertRaises(requests.exceptions.InvalidSchema):
            self.session.get("unknown://example.invalid/items")

    def test_requote_uri(self):
        self.assertEqual(requests.utils.requote_uri("/red pen/%7E"), "/red%20pen/~")

    def test_invalid_percent_escape(self):
        with self.assertRaises(requests.exceptions.InvalidURL):
            requests.utils.unquote_unreserved("/items/%ZZ")
        self.assertEqual(requests.utils.requote_uri("/items/%ZZ"), "/items/%25ZZ")


class TestUnicodeEncoding(unittest.TestCase):
    def test_domain_and_path_encoding(self):
        cases = (
            ("例子.invalid/搜索", "xn--fsqu00a.invalid/%E6%90%9C%E7%B4%A2"),
            ("bücher.invalid/café", "xn--bcher-kva.invalid/caf%C3%A9"),
            ("example.invalid/红 笔", "example.invalid/%E7%BA%A2%20%E7%AC%94"),
            ("example.invalid/📚", "example.invalid/%F0%9F%93%9A"),
        )
        for address, expected in cases:
            with self.subTest(address=address):
                prepared = requests.Request("GET", f"https://{address}").prepare()
                self.assertEqual(prepared.url, f"https://{expected}")

    def test_query_value_encoding(self):
        cases = (
            ("红 笔", "%E7%BA%A2+%E7%AC%94"),
            ("C++", "C%2B%2B"),
            ("a&b=c", "a%26b%3Dc"),
            ("50% #1", "50%25+%231"),
        )
        for value, expected in cases:
            with self.subTest(value=value):
                prepared = requests.Request("GET", URL, params={"q": value}).prepare()
                self.assertEqual(prepared.path_url, f"/items?q={expected}")

    def test_response_charset_decoding(self):
        cases = (
            ("utf-8", "蓝色铅笔 📦"),
            ("gb18030", "蓝色铅笔"),
            ("utf-16-le", "库存 8 支"),
            ("iso-8859-1", "café"),
        )
        for charset, text in cases:
            with self.subTest(charset=charset), BytesIO(text.encode(charset)) as stream:
                response = requests.Response()
                response.status_code = 200
                response.raw = stream
                response.headers["Content-Type"] = f"text/plain; charset={charset}"
                response.encoding = requests.utils.get_encoding_from_headers(
                    response.headers
                )
                self.assertEqual(response.encoding, charset)
                self.assertEqual(response.text, text)


class TestCompose(unittest.TestCase):
    def csv_response(self, text, status=200):
        response = requests.Response()
        response.status_code = status
        response.encoding = "utf-8"
        response.raw = BytesIO(text.encode("utf-8"))
        self.addCleanup(response.raw.close)
        return response

    def test_sample_budget(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "铅笔  12 件 × 0.80 元 = 9.60 元",
                "橡皮  6 件 × 1.30 元 = 7.80 元",
                "补货预算合计 17.40 元",
            ],
        )

    def test_quoted_product_and_fractional_prices(self):
        response = self.csv_response(
            '商品,数量,单价\n"铅笔,蓝色",3,0.10\n胶带,2,1.25'
        )
        with redirect_stdout(StringIO()) as output:
            ex05_compose.print_budget(response)
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "铅笔,蓝色  3 件 × 0.10 元 = 0.30 元",
                "胶带  2 件 × 1.25 元 = 2.50 元",
                "补货预算合计 2.80 元",
            ],
        )

    def test_header_only_budget_is_zero(self):
        response = self.csv_response("商品,数量,单价\n")
        with redirect_stdout(StringIO()) as output:
            ex05_compose.print_budget(response)
        self.assertEqual(output.getvalue(), "补货预算合计 0.00 元\n")

    def test_http_error_stops_before_csv_read(self):
        response = self.csv_response("服务不可用", status=503)
        with self.assertRaises(requests.HTTPError):
            ex05_compose.print_budget(response)
        self.assertEqual(response.raw.tell(), 0)


class TestOptions(unittest.TestCase):
    def test_hook_output_surrounds_manual_redirect(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        self.assertEqual(
            output.getvalue().splitlines(),
            [
                "响应钩子  POST /reports → 303",
                "待发送请求 GET https://example.invalid/reports/1",
                "响应钩子  GET /reports/1 → 200",
                "库存报告共计 4 种商品",
            ],
        )

    def test_303_prepares_get_without_post_body(self):
        with requests.Session() as session:
            session.trust_env = False
            session.mount("https://", ex06_options.ReportAdapter())
            response = session.post(
                "https://example.invalid/reports",
                json={"type": "inventory"},
                allow_redirects=False,
            )
            self.assertEqual(response.status_code, 303)
            self.assertEqual(response.history, [])
            follow_up = response.next
            self.assertIsInstance(follow_up, requests.PreparedRequest)
            self.assertEqual(follow_up.method, "GET")
            self.assertEqual(follow_up.url, "https://example.invalid/reports/1")
            self.assertIsNone(follow_up.body)
            self.assertNotIn("Content-Type", follow_up.headers)

            report = session.send(follow_up, allow_redirects=False)
            self.assertEqual(report.json(), {"items": 4})
            self.assertIsNone(report.next)

    def test_no_redirect_stops_after_first_response(self):
        def direct_response(request, **kwargs):
            response = requests.Response()
            response.request = request
            response.url = request.url
            response.status_code = 200
            response.raw = BytesIO()
            return response

        with (
            patch.object(
                ex06_options.ReportAdapter, "send", side_effect=direct_response
            ) as send,
            redirect_stdout(StringIO()) as output,
        ):
            ex06_options.main()
        send.assert_called_once()
        self.assertEqual(output.getvalue(), "响应钩子  POST /reports → 200\n")


if __name__ == "__main__":
    unittest.main()

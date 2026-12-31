"""用 unittest 离线测试本项目的 urllib3。运行 python3 -B -m unittest -v test_local。"""

import gzip
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

# 复用示例中的源码路径校验和内存版本号，导入后恢复搜索路径。
with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    from examples_local.ex01_basic import load_local_urllib3
    from examples_local.ex05_compose import sales_by_category
    from examples_local.ex06_options import capture_form
    from examples_local.ex07_unicode import echo_response

    urllib3 = load_local_urllib3()


URL = "http://example.invalid/items"


def reply(body=b"", *, status="200 OK", headers=()):
    """为底层连接构造一份可读取的 HTTP 响应报文。"""
    lines = [
        f"HTTP/1.1 {status}",
        *headers,
        f"Content-Length: {len(body)}",
        "Connection: close",
    ]
    return BytesIO("\r\n".join(lines).encode("ascii") + b"\r\n\r\n" + body)


class RequestTests(unittest.TestCase):
    def setUp(self):
        self.http = urllib3.PoolManager()
        self.addCleanup(self.http.clear)
        transport = patch("urllib3.util.connection.create_connection")
        self.connect = transport.start()
        self.addCleanup(transport.stop)
        self.sock = self.connect.return_value
        self.sent = bytearray()
        self.sock.sendall.side_effect = self.sent.extend

    def test_get_with_query_fields(self):
        self.sock.makefile.return_value = reply(
            b"tea", headers=["Content-Type: text/plain"]
        )
        with patch.object(urllib3, "_DEFAULT_POOL", self.http):
            response = urllib3.request("GET", URL, fields={"q": "green tea"})

        self.assertTrue(self.sent.startswith(b"GET /items?q=green+tea HTTP/1.1\r\n"))
        self.assertEqual(response.status, 200)
        self.assertEqual(response.headers["content-type"], "text/plain")
        self.assertEqual(response.data, b"tea")

    def test_query_encoding_and_json_round_trip(self):
        cases = [
            ("abc-_.~", "abc-_.~"),
            ("a b", "a+b"),
            ("a+b", "a%2Bb"),
            ("a&b=c", "a%26b%3Dc"),
            ("a/b?x#y", "a%2Fb%3Fx%23y"),
            ("%20", "%2520"),
            ("绿茶", "%E7%BB%BF%E8%8C%B6"),
            ("绿茶 + 🍋", "%E7%BB%BF%E8%8C%B6+%2B+%F0%9F%8D%8B"),
            # 同样显示为 café 的两种 Unicode 序列应分别保留。
            ("café", "caf%C3%A9"),
            ("cafe\u0301", "cafe%CC%81"),
        ]
        self.sock.makefile.side_effect = lambda mode: echo_response(bytes(self.sent))
        for query, encoded in cases:
            with self.subTest(query=query, encoded=encoded):
                self.sent.clear()
                response = self.http.request("GET", URL, fields={"q": query})
                request_line = self.sent.split(b"\r\n", 1)[0].decode("ascii")
                self.assertEqual(request_line, f"GET /items?q={encoded} HTTP/1.1")
                self.assertEqual(response.json(), {"回显": query})

    def test_empty_fields_do_not_append_a_query(self):
        for fields in (None, {}, []):
            with self.subTest(fields=fields):
                self.sent.clear()
                self.sock.makefile.return_value = reply()
                self.http.request("GET", URL, fields=fields)
                self.assertTrue(self.sent.startswith(b"GET /items HTTP/1.1\r\n"))

    def test_post_json_and_parse_response(self):
        self.sock.makefile.return_value = reply(
            b'{"created":true}',
            status="201 Created",
            headers=["Content-Type: application/json"],
        )
        item = {"name": "茶", "quantity": 2}
        response = self.http.request("POST", URL, json=item)

        headers, body = self.sent.split(b"\r\n\r\n", 1)
        self.assertIn(b"content-type: application/json", headers.lower())
        self.assertEqual(json.loads(body), item)
        self.assertEqual(response.status, 201)
        self.assertEqual(response.json(), {"created": True})

    def test_body_and_json_are_mutually_exclusive(self):
        with self.assertRaises(TypeError):
            self.http.request("POST", URL, body=b"data", json={"quantity": 2})
        self.connect.assert_not_called()

    def test_post_rejects_form_fields_with_explicit_body(self):
        with self.assertRaises(TypeError):
            self.http.request("POST", URL, fields={"item": "tea"}, body=b"data")
        self.connect.assert_not_called()

    def test_unsupported_url_scheme_fails_before_connecting(self):
        with self.assertRaises(urllib3.exceptions.URLSchemeUnknown) as error:
            self.http.request("GET", "ftp://example.invalid/items")
        self.assertEqual(error.exception.scheme, "ftp")
        self.connect.assert_not_called()

    def test_method_with_spaces_is_rejected(self):
        with self.assertRaises(ValueError):
            self.http.request("BAD METHOD", URL)
        self.connect.assert_not_called()

    def test_closed_pool_rejects_requests(self):
        pool = self.http.connection_from_url(URL)
        pool.close()
        with self.assertRaises(urllib3.exceptions.ClosedPoolError) as error:
            pool.request("GET", "/items")
        self.assertIs(error.exception.pool, pool)
        self.connect.assert_not_called()

    def test_not_found_returns_status_and_body_without_retry(self):
        self.sock.makefile.return_value = reply(b"missing", status="404 Not Found")
        response = self.http.request("GET", URL)
        self.assertEqual(response.status, 404)
        self.assertEqual(response.data, b"missing")
        self.connect.assert_called_once()

    def test_json_distinguishes_malformed_json_from_invalid_utf8(self):
        cases = [
            (b'{"item":}', json.JSONDecodeError),
            (b'{"item":"\xff"}', UnicodeDecodeError),
        ]
        for body, expected_error in cases:
            with self.subTest(body=body):
                self.sock.makefile.return_value = reply(
                    body, headers=["Content-Type: application/json"]
                )
                response = self.http.request("GET", URL)
                with self.assertRaises(expected_error):
                    response.json()

    def test_no_content_response_has_empty_body(self):
        # 204 响应不携带 Content-Length。
        self.sock.makefile.return_value = BytesIO(
            b"HTTP/1.1 204 No Content\r\nConnection: close\r\n\r\n"
        )
        response = self.http.request("GET", URL)
        self.assertEqual(response.status, 204)
        self.assertEqual(response.data, b"")
        with self.assertRaises(json.JSONDecodeError):
            response.json()

    def test_zero_length_read_preserves_the_body(self):
        self.sock.makefile.return_value = reply(b"abc")
        response = self.http.request("GET", URL, preload_content=False)
        self.addCleanup(response.close)
        self.assertEqual(response.read(0), b"")
        self.assertEqual(response.read(), b"abc")
        self.assertEqual(response.read(), b"")

    def test_stream_releases_connection_after_reading(self):
        self.sock.makefile.return_value = reply(b"abcdefg")
        response = self.http.request("GET", URL, preload_content=False)
        self.addCleanup(response.close)
        self.assertIsNotNone(response.connection)
        self.assertEqual(list(response.stream(3)), [b"abc", b"def", b"g"])
        self.assertIsNone(response.connection)

    def test_gzip_decoding(self):
        self.sock.makefile.return_value = reply(
            gzip.compress(b"inventory"), headers=["Content-Encoding: gzip"]
        )
        response = self.http.request("GET", URL)
        self.assertEqual(response.data, b"inventory")

    def test_invalid_gzip_body_raises_decode_error(self):
        self.sock.makefile.return_value = reply(
            b"plain text", headers=["Content-Encoding: gzip"]
        )
        with self.assertRaises(urllib3.exceptions.DecodeError):
            self.http.request("GET", URL)

    def test_relative_redirect(self):
        self.sock.makefile.side_effect = [
            reply(status="302 Found", headers=["Location: /new"]),
            reply(b"moved"),
        ]
        response = self.http.request("GET", URL)
        self.assertIn(b"GET /new HTTP/1.1\r\n", self.sent)
        self.assertEqual(response.data, b"moved")

    def test_get_retries_on_503(self):
        self.sock.makefile.side_effect = [
            reply(status="503 Service Unavailable"),
            reply(b"ready"),
        ]
        retry = urllib3.Retry(total=1, status_forcelist={503})
        response = self.http.request("GET", URL, retries=retry)
        self.assertEqual(self.sent.count(b"GET /items HTTP/1.1\r\n"), 2)
        self.assertEqual([entry.status for entry in response.retries.history], [503])
        self.assertEqual(response.data, b"ready")

    def test_post_skips_status_retry_by_default(self):
        self.sock.makefile.return_value = reply(status="503 Service Unavailable")
        retry = urllib3.Retry(total=1, status_forcelist={503})
        response = self.http.request("POST", URL, retries=retry)
        self.assertEqual(response.status, 503)
        self.assertEqual(response.retries.history, ())
        self.connect.assert_called_once()

    def test_retry_limit_raises_max_retry_error(self):
        self.sock.makefile.side_effect = [
            reply(status="503 Service Unavailable"),
            reply(status="503 Service Unavailable"),
        ]
        retry = urllib3.Retry(total=1, status_forcelist={503})
        with self.assertRaises(urllib3.exceptions.MaxRetryError):
            self.http.request("GET", URL, retries=retry)
        self.assertEqual(self.connect.call_count, 2)

    def test_zero_retries_returns_first_failure_when_not_raising(self):
        self.sock.makefile.return_value = reply(status="503 Service Unavailable")
        retry = urllib3.Retry(total=0, status_forcelist={503}, raise_on_status=False)
        response = self.http.request("GET", URL, retries=retry)
        self.assertEqual(response.status, 503)
        self.connect.assert_called_once()

    def test_connect_and_read_timeouts(self):
        self.sock.makefile.return_value = reply()
        timeout = urllib3.Timeout(connect=1.5, read=4.0)
        self.http.request("GET", URL, timeout=timeout)
        self.assertEqual(self.connect.call_args.args[1], 1.5)
        self.sock.settimeout.assert_called_once_with(4.0)

    def test_disabled_retries_propagate_connect_timeout(self):
        self.connect.side_effect = TimeoutError("timed out")
        with self.assertRaises(urllib3.exceptions.ConnectTimeoutError) as error:
            self.http.request("GET", URL, retries=False)
        self.assertIs(error.exception.__cause__, self.connect.side_effect)
        self.connect.assert_called_once()


class CoreApiTests(unittest.TestCase):
    def test_proxy_manager_rejects_unsupported_scheme(self):
        with self.assertRaises(urllib3.exceptions.ProxySchemeUnknown):
            urllib3.ProxyManager("ftp://proxy.invalid:8080")

    def test_pool_rejects_missing_host(self):
        with urllib3.PoolManager() as http:
            for host in (None, ""):
                with self.subTest(host=host):
                    with self.assertRaises(urllib3.exceptions.LocationValueError):
                        http.connection_from_host(host)

    def test_pool_reuse_by_origin(self):
        with urllib3.PoolManager() as http:
            pool = http.connection_from_url(URL)
            other_path = http.connection_from_url("http://example.invalid/other")
            self.assertIs(pool, other_path)
            secure = http.connection_from_url("https://example.invalid/items")
            self.assertIsNot(pool, secure)
            self.assertIsInstance(secure, urllib3.HTTPSConnectionPool)

    def test_total_timeout_limits_remaining_read_time(self):
        timeout = urllib3.Timeout(total=5, connect=2, read=8)
        self.assertEqual(timeout.connect_timeout, 2)
        with patch("urllib3.util.timeout.time") as clock:
            clock.monotonic.side_effect = [10.0, 11.5]
            timeout.start_connect()
            self.assertEqual(timeout.read_timeout, 3.5)

    def test_explicit_none_disables_connect_and_read_timeouts(self):
        timeout = urllib3.Timeout(connect=None, read=None)
        self.assertIsNone(timeout.connect_timeout)
        self.assertIsNone(timeout.read_timeout)

    def test_timeout_rejects_invalid_timer_state(self):
        timeout = urllib3.Timeout(total=5)
        with self.assertRaises(urllib3.exceptions.TimeoutStateError):
            timeout.get_connect_duration()
        timeout.start_connect()
        with self.assertRaises(urllib3.exceptions.TimeoutStateError):
            timeout.start_connect()

    def test_timeout_rejects_nonpositive_values_and_booleans(self):
        for name in ("total", "connect", "read"):
            for value in (0, -1, True, False):
                with self.subTest(name=name, value=value):
                    with self.assertRaises(ValueError):
                        urllib3.Timeout(**{name: value})

    def test_exhausted_total_timeout_never_gives_negative_read_time(self):
        timeout = urllib3.Timeout(total=2)
        with patch("urllib3.util.timeout.time") as clock:
            clock.monotonic.return_value = 10.0
            timeout.start_connect()
            for elapsed in (2.0, 2.5):
                with self.subTest(elapsed=elapsed):
                    clock.monotonic.return_value = 10.0 + elapsed
                    self.assertEqual(timeout.read_timeout, 0)

    def test_retry_after_is_capped_for_large_values(self):
        retry = urllib3.Retry(retry_after_max=60)
        cases = [(0, 0), (59, 59), (60, 60), (61, 60), (10**20, 60)]
        for seconds, expected in cases:
            with self.subTest(seconds=seconds):
                self.assertEqual(retry.parse_retry_after(str(seconds)), expected)

    def test_invalid_retry_after_raises_invalid_header(self):
        retry = urllib3.Retry()
        for value in ("-1", "1.5", "tomorrow"):
            with self.subTest(value=value):
                with self.assertRaises(urllib3.exceptions.InvalidHeader):
                    retry.parse_retry_after(value)

    def test_empty_header_value_differs_from_missing_header(self):
        headers = urllib3.HTTPHeaderDict({"X-Tag": ""})
        self.assertEqual(headers.getlist("X-Tag"), [""])
        self.assertEqual(headers.getlist("X-Missing"), [])
        self.assertIsNone(headers.get("X-Missing"))

    def test_header_names_are_case_insensitive_and_allow_repeats(self):
        headers = urllib3.HTTPHeaderDict()
        headers.add("X-Tag", "red")
        headers.add("x-tag", "blue")
        self.assertEqual(headers.getlist("X-TAG"), ["red", "blue"])
        self.assertEqual(headers["x-tag"], "red, blue")

    def test_parse_url_encodes_path_and_omits_fragment_from_request(self):
        url = urllib3.util.parse_url("https://EXAMPLE.invalid/a b?q=tea#top")
        self.assertEqual(url.host, "example.invalid")
        self.assertEqual(url.request_uri, "/a%20b?q=tea")
        self.assertEqual(url.fragment, "top")

    def test_empty_url_defaults_to_root_request_uri(self):
        url = urllib3.util.parse_url("")
        self.assertIsNone(url.host)
        self.assertIsNone(url.path)
        self.assertEqual(url.request_uri, "/")

    def test_url_port_boundaries(self):
        for port in (0, 65535):
            with self.subTest(port=port):
                url = urllib3.util.parse_url(f"http://example.invalid:{port}/")
                self.assertEqual(url.port, port)
        for port in (-1, 65536):
            with self.subTest(port=port):
                with self.assertRaises(urllib3.exceptions.LocationParseError):
                    urllib3.util.parse_url(f"http://example.invalid:{port}/")


class SalesByCategoryTests(unittest.TestCase):
    def report(self, rows):
        csv_data = ("类别,商品,销量\r\n" + rows).encode("utf-8")
        response = urllib3.HTTPResponse(
            body=BytesIO(gzip.compress(csv_data)),
            status=200,
            headers={"Content-Encoding": "gzip"},
            preload_content=False,
        )
        self.addCleanup(response.close)
        return response

    def test_sums_categories_and_parses_quoted_commas(self):
        response = self.report(
            '文具,"记号笔,蓝色",8\r\n'
            "收纳,文件夹,6\r\n"
            "文具,便签本,5\r\n"
            "收纳,资料盒,3\r\n"
        )
        totals = sales_by_category(response)
        self.assertEqual(totals.most_common(), [("文具", 13), ("收纳", 9)])
        self.assertEqual(totals.total(), 22)
        self.assertTrue(response.closed)

    def test_header_only_report_has_no_sales(self):
        response = self.report("")
        self.assertEqual(sales_by_category(response), {})
        self.assertTrue(response.closed)

    def test_quoted_product_can_span_lines(self):
        response = self.report('纸品,"笔记本\r\n大号",12\r\n纸品,信纸,4\r\n')
        self.assertEqual(sales_by_category(response), {"纸品": 16})

    def test_invalid_quantity_raises_and_closes_response(self):
        response = self.report("文具,铅笔,3\r\n文具,橡皮,未知\r\n")
        with self.assertRaises(ValueError):
            sales_by_category(response)
        self.assertTrue(response.closed)


class CaptureFormTests(unittest.TestCase):
    def setUp(self):
        self.http = urllib3.PoolManager()
        self.addCleanup(self.http.clear)

    def test_urlencoded_form_uses_plus_for_spaces(self):
        content_type, body = capture_form(self.http, encode_multipart=False)
        self.assertEqual(content_type, "application/x-www-form-urlencoded")
        self.assertEqual(body, "item=green+tea&qty=2")

    def test_custom_boundary_separates_both_form_fields(self):
        content_type, body = capture_form(self.http, multipart_boundary="test-form")
        self.assertEqual(content_type, "multipart/form-data; boundary=test-form")
        self.assertEqual(
            body,
            "--test-form\r\n"
            'Content-Disposition: form-data; name="item"\r\n\r\ngreen tea\r\n'
            "--test-form\r\n"
            'Content-Disposition: form-data; name="qty"\r\n\r\n2\r\n'
            "--test-form--\r\n",
        )

    def test_default_boundary_matches_header_and_body(self):
        content_type, body = capture_form(self.http)
        media_type, _, boundary = content_type.partition("; boundary=")
        self.assertEqual(media_type, "multipart/form-data")
        self.assertTrue(boundary)
        self.assertEqual(body.count(f"--{boundary}\r\n"), 2)
        self.assertTrue(body.endswith(f"--{boundary}--\r\n"))


if __name__ == "__main__":
    unittest.main()

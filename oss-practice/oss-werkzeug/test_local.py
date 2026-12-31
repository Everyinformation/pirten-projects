"""Werkzeug 基本用法与核心 API 测试。运行 python3 -I -B test_local.py -v。"""

import csv
import json
import sys
import unittest
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# 隔离模式下也能导入本项目的 Werkzeug 和 examples_local。
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
# 未安装 MarkupSafe 时，使用工作区内相邻的依赖源码。
sys.path.append(str(ROOT.parent / "oss-markupsafe" / "src"))

import werkzeug
from werkzeug import Client, Request, Response
from werkzeug.datastructures import Headers, MultiDict
from werkzeug.exceptions import (
    BadRequest,
    BadRequestKeyError,
    MethodNotAllowed,
    NotFound,
    PreconditionFailed,
    RequestedRangeNotSatisfiable,
    RequestEntityTooLarge,
    UnsupportedMediaType,
)
from werkzeug.http import parse_options_header
from werkzeug.routing import BuildError, Map, Rule
from werkzeug.routing.exceptions import DuplicateRuleError
from werkzeug.test import ClientRedirectError
from werkzeug.utils import redirect

from examples_local import ex05_compose, ex06_options

if Path(werkzeug.__file__).resolve() != ROOT / "src/werkzeug/__init__.py":
    raise ImportError("测试必须使用本项目 src/werkzeug 中的源码")


class RequestTests(unittest.TestCase):
    def test_path_and_query_parameters(self):
        with Request.from_values("/books?tag=web&tag=python&page=2") as request:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.path, "/books")
            self.assertEqual(request.args.getlist("tag"), ["web", "python"])
            self.assertEqual(request.args.get("page", type=int), 2)

    def test_form_and_query_are_separate(self):
        fields = MultiDict([("tag", "web"), ("tag", "python")])
        with Request.from_values("/?tag=all", method="POST", data=fields) as request:
            self.assertEqual(request.args["tag"], "all")
            self.assertEqual(request.form.getlist("tag"), ["web", "python"])
            self.assertEqual(request.values.getlist("tag"), ["all", "web", "python"])

    def test_json_body(self):
        payload = {"title": "月球花园", "copies": 2}
        with Request.from_values(method="POST", json=payload) as request:
            self.assertTrue(request.is_json)
            self.assertEqual(request.get_json(), payload)

    def test_request_headers(self):
        headers = {"Accept": "text/plain;q=0.5, application/json"}
        with Request.from_values(headers=headers) as request:
            self.assertEqual(request.headers["accept"], headers["Accept"])
            choices = ["text/plain", "application/json"]
            self.assertEqual(
                request.accept_mimetypes.best_match(choices), "application/json"
            )

    def test_missing_and_blank_query_values(self):
        with Request.from_values("/?tag=&tag=web") as request:
            self.assertIsNone(request.args.get("missing"))
            self.assertEqual(request.args.getlist("missing"), [])
            self.assertEqual(request.args.get("tag", "default"), "")
            self.assertEqual(request.args.getlist("tag"), ["", "web"])

    def test_numeric_conversion_skips_invalid_values_but_keeps_zero(self):
        with Request.from_values("/?n=bad&n=0&n=&n=-1") as request:
            self.assertEqual(request.args.get("n", 42, type=int), 42)
            self.assertEqual(request.args.getlist("n", type=int), [0, -1])

    def test_json_null_is_valid(self):
        with Request.from_values(
            method="POST", data=b"null", content_type="application/json"
        ) as request:
            self.assertIsNone(request.get_json())

    def test_empty_or_invalid_json(self):
        for body in (b"", b"  ", b"{"):
            with self.subTest(body=body), Request.from_values(
                method="POST", data=body, content_type="application/json"
            ) as request:
                self.assertIsNone(request.get_json(silent=True))
                with self.assertRaises(BadRequest):
                    request.get_json()

    def test_request_body_at_and_over_size_limit(self):
        with Request.from_values(method="POST", data=b"1234") as request:
            request.max_content_length = 4
            self.assertEqual(request.get_data(), b"1234")
        with Request.from_values(method="POST", data=b"12345") as request:
            request.max_content_length = 4
            with self.assertRaises(RequestEntityTooLarge):
                request.get_data()

    def test_missing_required_form_field(self):
        with Request.from_values(method="POST", data={"id": "7"}) as request:
            with self.assertRaises(BadRequestKeyError) as caught:
                request.form["action"]
            self.assertEqual(caught.exception.args, ("action",))
            self.assertEqual(caught.exception.code, 400)

    def test_json_rejects_wrong_content_type(self):
        with Request.from_values(
            method="POST", data=b'{"id": 7}', content_type="text/plain"
        ) as request:
            self.assertIsNone(request.get_json(silent=True))
            with self.assertRaises(UnsupportedMediaType):
                request.get_json()


class ResponseTests(unittest.TestCase):
    def test_utf8_body_and_content_length(self):
        with Response("可借", status=201) as response:
            self.assertEqual(response.status_code, 201)
            self.assertEqual(response.text, "可借")
            self.assertEqual(response.get_data(), "可借".encode("utf-8"))
            self.assertEqual(response.content_length, len(response.get_data()))

    def test_repeated_headers(self):
        headers = Headers()
        headers.add("X-Tag", "web")
        headers.add("X-Tag", "python")
        with Response(headers=headers) as response:
            self.assertEqual(response.headers.getlist("x-tag"), ["web", "python"])

    def test_streamed_body(self):
        with Response(iter(["first", "second"])) as response:
            self.assertTrue(response.is_streamed)
            self.assertEqual(list(response.iter_encoded()), [b"first", b"second"])

    def test_matching_etag_returns_not_modified(self):
        with Request.from_values(headers={"If-None-Match": '"v1"'}) as request:
            with Response("book details") as response:
                response.etag = "v1"
                response.apply_conditions(request)
                self.assertEqual(response.status_code, 304)
                self.assertEqual(response.get_data(), b"")

    def test_empty_response_bodies(self):
        for body in (None, "", b"", []):
            with self.subTest(body=body), Response(body) as response:
                self.assertEqual(response.get_data(), b"")
                self.assertEqual(response.calculate_content_length(), 0)

    def test_none_removes_location_header(self):
        with Response(status=303) as response:
            response.location = "/books/7"
            self.assertEqual(response.headers["Location"], "/books/7")
            response.location = None
            self.assertNotIn("Location", response.headers)

    def test_range_end_is_clamped_to_last_byte(self):
        with Request.from_values(headers={"Range": "bytes=3-999999999999"}) as request:
            with Response(b"abcd") as response:
                response.apply_conditions(request)
                response.apply_range(request)
                self.assertEqual(response.status_code, 206)
                self.assertEqual(response.headers["Content-Range"], "bytes 3-3/4")
                self.assertEqual(response.get_data(), b"d")

    def test_range_start_past_last_byte(self):
        with Request.from_values(headers={"Range": "bytes=4-"}) as request:
            with Response(b"abcd") as response:
                response.apply_conditions(request)
                with self.assertRaises(RequestedRangeNotSatisfiable):
                    response.apply_range(request)

    def test_blank_status_is_invalid(self):
        with self.assertRaises(ValueError):
            Response(status="   ")

    def test_malformed_json_response(self):
        with Response('{"id":}', mimetype="application/json") as response:
            with self.assertRaises(json.JSONDecodeError):
                response.get_json()
            self.assertIsNone(response.get_json(silent=True))

    def test_stale_etag_rejects_update(self):
        with Request.from_values(method="PUT", headers={"If-Match": '"v1"'}) as request:
            with Response("book details") as response:
                response.etag = "v2"
                with self.assertRaises(PreconditionFailed) as caught:
                    response.apply_conditions(request)
                self.assertEqual(caught.exception.code, 412)


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.routes = Map([Rule("/books/<int:id>", endpoint="book", methods=["GET"])])

    def test_match_converts_id_to_integer(self):
        with Request.from_values("/books/7") as request:
            adapter = self.routes.bind_to_request(request)
            self.assertEqual(adapter.match(), ("book", {"id": 7}))

    def test_build_appends_query_parameters(self):
        adapter = self.routes.bind("example.test")
        url = adapter.build("book", {"id": 7, "page": 2})
        self.assertEqual(url, "/books/7?page=2")

    def test_non_numeric_id_does_not_match(self):
        adapter = self.routes.bind("example.test")
        with self.assertRaises(NotFound):
            adapter.match("/books/abc")

    def test_method_not_allowed(self):
        adapter = self.routes.bind("example.test")
        with self.assertRaises(MethodNotAllowed) as caught:
            adapter.match("/books/7", method="POST")
        self.assertCountEqual(caught.exception.valid_methods, ["GET", "HEAD"])

    def test_integer_bounds_for_matching_and_building(self):
        rule = Rule("/pages/<int(min=1,max=100):page>", endpoint="page")
        adapter = Map([rule]).bind("example.test")
        for page in (1, 100):
            with self.subTest(page=page):
                path = f"/pages/{page}"
                self.assertEqual(adapter.match(path), ("page", {"page": page}))
                self.assertEqual(adapter.build("page", {"page": page}), path)
        for page in (0, 101, 10**100):
            with self.subTest(page=page):
                with self.assertRaises(NotFound):
                    adapter.match(f"/pages/{page}")
                with self.assertRaises(BuildError):
                    adapter.build("page", {"page": page})

    def test_build_with_none_values(self):
        adapter = self.routes.bind("example.test")
        with self.assertRaises(BuildError):
            adapter.build("book", {"id": None})
        url = adapter.build("book", {"id": 0, "page": None})
        self.assertEqual(url, "/books/0")

    def test_rule_requires_leading_slash(self):
        with self.assertRaises(ValueError):
            Rule("books/<int:id>", endpoint="book")

    def test_unknown_converter(self):
        with self.assertRaisesRegex(LookupError, "unknown_type"):
            self.routes.add(Rule("/items/<unknown_type:id>", endpoint="item"))

    def test_duplicate_rule_is_rejected(self):
        duplicate = Rule("/books/<int:id>", endpoint="other", methods=["GET"])
        with self.assertRaises(DuplicateRuleError) as caught:
            self.routes.add(duplicate)
        self.assertEqual(caught.exception.existing.endpoint, "book")
        self.assertIs(caught.exception.duplicate, duplicate)


class ClientTests(unittest.TestCase):
    def test_request_application(self):
        @Request.application
        def greet(request):
            return Response(f"Hello, {request.args.get('name', 'World')}!")

        client = Client(greet)
        with client.get("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.text, "Hello, World!")
        with client.get("/?name=Werkzeug") as response:
            self.assertEqual(response.text, "Hello, Werkzeug!")

    def test_http_exception_becomes_response(self):
        @Request.application
        def missing(request):
            raise NotFound()

        with Client(missing).get("/missing") as response:
            self.assertEqual(response.status_code, 404)

    def test_head_omits_body_but_keeps_length(self):
        with Client(Response(b"book")).head("/") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content_length, 4)
            self.assertEqual(response.get_data(), b"")

    def test_post_redirects_to_get(self):
        @Request.application
        def save(request):
            if request.method == "POST":
                return redirect("/books/7", code=303)
            return Response(request.path)

        with Client(save).post("/books", follow_redirects=True) as response:
            self.assertEqual([r.status_code for r in response.history], [303])
            self.assertEqual(response.request.method, "GET")
            self.assertEqual(response.text, "/books/7")

    def test_conflicting_request_body_arguments(self):
        client = Client(Response())
        with self.assertRaisesRegex(TypeError, "json and data"):
            client.post("/books", json={"id": 7}, data={"id": "8"})

    def test_conflicting_query_string_arguments(self):
        client = Client(Response())
        with self.assertRaisesRegex(ValueError, "Query string"):
            client.get("/books?page=1", query_string={"page": 2})

    def test_json_errors_become_distinct_http_responses(self):
        @Request.application
        def accept_json(request):
            request.get_json()
            return Response(status=204)

        client = Client(accept_json)
        for content_type, body, expected in [
            ("application/json", b'{"id":}', 400),
            ("text/plain", b'{"id": 7}', 415),
        ]:
            with self.subTest(content_type=content_type):
                with client.post(
                    "/books", data=body, content_type=content_type
                ) as response:
                    self.assertEqual(response.status_code, expected)

    def test_redirect_loop_is_detected(self):
        @Request.application
        def loop(request):
            return redirect(request.path)

        with self.assertRaises(ClientRedirectError):
            Client(loop).get("/loop", follow_redirects=True)


class Ex05ComposeTests(unittest.TestCase):
    def setUp(self):
        self.client = Client(ex05_compose.application)

    def test_csv_download_headers(self):
        with self.client.get("/books.csv") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/csv")
            self.assertEqual(response.mimetype_params["charset"], "utf-8")
            disposition = response.headers["Content-Disposition"]
            kind, options = parse_options_header(disposition)
            self.assertEqual(kind, "attachment")
            self.assertEqual(options["filename"], "books.csv")
            self.assertEqual(response.content_length, len(response.get_data()))

    def test_csv_round_trip_preserves_unicode_and_quoted_fields(self):
        with self.client.get("/books.csv") as response:
            text = response.get_data().decode("utf-8")
        self.assertIn('8,"云朵图鉴, ""春季版""",已借出\n', text)
        with StringIO(text, newline="") as stream:
            self.assertEqual(list(csv.reader(stream)), ex05_compose.ROWS)

    def test_unknown_download_path_returns_404(self):
        with self.client.get("/missing.csv") as response:
            self.assertEqual(response.status_code, 404)
            self.assertNotIn("Content-Disposition", response.headers)


class Ex06OptionsTests(unittest.TestCase):
    def setUp(self):
        self.values = {"id": 7, "width": 240, "format": "webp"}

    def test_default_query_order(self):
        adapter = ex06_options.cover_adapter()
        self.assertEqual(
            adapter.build("cover", self.values),
            "/library/covers/7?width=240&format=webp",
        )

    def test_sorted_query_parameters(self):
        adapter = ex06_options.cover_adapter(sort_parameters=True)
        self.assertEqual(
            adapter.build("cover", self.values),
            "/library/covers/7?format=webp&width=240",
        )

    def test_omit_extra_query_parameters(self):
        adapter = ex06_options.cover_adapter(build_only=True, sort_parameters=True)
        url = adapter.build("cover", self.values, append_unknown=False)
        self.assertEqual(url, "/library/covers/7")

    def test_absolute_https_url(self):
        adapter = ex06_options.cover_adapter(build_only=True, sort_parameters=True)
        url = adapter.build(
            "cover", self.values, force_external=True, url_scheme="https"
        )
        self.assertEqual(
            url, "https://example.test/library/covers/7?format=webp&width=240"
        )

    def test_match_uses_path_without_mount_prefix(self):
        adapter = ex06_options.cover_adapter()
        self.assertTrue(adapter.test("/covers/7"))
        self.assertEqual(adapter.match("/covers/7"), ("cover", {"id": 7}))
        self.assertFalse(adapter.test("/library/covers/7"))

    def test_build_only_rule_builds_but_does_not_match(self):
        adapter = ex06_options.cover_adapter(build_only=True)
        self.assertEqual(adapter.build("cover", {"id": 7}), "/library/covers/7")
        self.assertFalse(adapter.test("/covers/7"))
        with self.assertRaises(NotFound):
            adapter.match("/covers/7")


if __name__ == "__main__":
    unittest.main()

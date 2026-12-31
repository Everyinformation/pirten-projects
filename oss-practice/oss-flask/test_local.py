"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import csv
import io
import sys
import tomllib
import unittest
from importlib import metadata
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

# 已安装的依赖优先，缺少时可从同级的离线源码目录导入。
for package in ("blinker", "click", "itsdangerous", "jinja", "markupsafe", "werkzeug"):
    source = ROOT.parent / f"oss-{package}" / "src"
    if source.is_dir():
        sys.path.append(str(source))

import flask
from werkzeug.routing import BuildError

from examples_local import ex05_compose, ex06_options, ex07_unicode


def setUpModule():
    if Path(flask.__file__).resolve() != ROOT / "src/flask/__init__.py":
        raise ImportError("测试必须使用当前项目的 src/flask")

    # 源码版 Werkzeug 没有安装元数据，测试客户端需要读取其版本号。
    try:
        metadata.version("werkzeug")
    except metadata.PackageNotFoundError:
        config = ROOT.parent / "oss-werkzeug/pyproject.toml"
        project = tomllib.loads(config.read_text(encoding="utf-8"))["project"]
        tmp = unittest.enterModuleContext(TemporaryDirectory())
        info = Path(tmp) / "werkzeug.egg-info"
        info.mkdir()
        (info / "PKG-INFO").write_text(
            f"Name: {project['name']}\nVersion: {project['version']}\n",
            encoding="utf-8",
        )
        sys.path.append(tmp)
        unittest.addModuleCleanup(sys.path.remove, tmp)


class FlaskAPITests(unittest.TestCase):
    def setUp(self):
        self.app = flask.Flask(__name__)
        self.app.config.from_mapping(TESTING=True)
        self.client = self.app.test_client()

        @self.app.route("/")
        def index():
            return "Hello, World!"

        @self.app.get("/items/<int:item_id>")
        def item(item_id):
            return {"id": item_id}

        @self.app.post("/echo-json")
        def echo_json():
            return flask.jsonify(flask.request.get_json())

    def test_homepage(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "text/html")
        self.assertEqual(response.get_data(as_text=True), "Hello, World!")

    def test_empty_string_is_valid_response(self):
        @self.app.get("/empty")
        def empty():
            return ""

        response = self.client.get("/empty")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, b"")

    def test_none_is_invalid_view_return(self):
        @self.app.get("/none")
        def no_response():
            return None

        with self.assertRaisesRegex(TypeError, "did not return a valid response"):
            self.client.get("/none")

    def test_integer_path_and_json_response(self):
        response = self.client.get("/items/42")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.is_json)
        self.assertEqual(response.get_json(), {"id": 42})

    def test_zero_and_large_integer_paths(self):
        for item_id in (0, 2**64):
            with self.subTest(item_id=item_id):
                response = self.client.get(f"/items/{item_id}")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {"id": item_id})

    def test_missing_or_negative_integer_path(self):
        for path in ("/items/", "/items/-1"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_non_integer_path_returns_404(self):
        self.assertEqual(self.client.get("/items/abc").status_code, 404)

    def test_disallowed_method_returns_405(self):
        response = self.client.post("/")
        self.assertEqual(response.status_code, 405)
        self.assertIn("GET", response.allow)
        self.assertNotIn("POST", response.allow)

    def test_repeated_query_parameters(self):
        @self.app.get("/search")
        def search():
            return {"tags": flask.request.args.getlist("tag")}

        tags = ["纸 & 笔", "C++"]
        response = self.client.get("/search", query_string={"tag": tags})
        self.assertEqual(response.get_json(), {"tags": tags})

    def test_missing_and_empty_query_values(self):
        with self.app.test_request_context("/search"):
            self.assertIsNone(flask.request.args.get("tag"))
            self.assertEqual(flask.request.args.getlist("tag"), [])
        with self.app.test_request_context("/search?tag="):
            self.assertEqual(flask.request.args.get("tag"), "")
            self.assertEqual(flask.request.args.getlist("tag"), [""])

    def test_post_json_with_status_and_location(self):
        @self.app.route("/items", methods=["POST"])
        def create_item():
            data = flask.request.get_json()
            location = flask.url_for("item", item_id=1)
            return flask.jsonify(id=1, name=data["name"]), 201, {"Location": location}

        response = self.client.post("/items", json={"name": "pen"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.headers["Location"], "/items/1")
        self.assertEqual(response.get_json(), {"id": 1, "name": "pen"})

    def test_json_null_round_trip(self):
        # 显式发送 JSON null，避免把 None 当作省略请求体。
        response = self.client.post(
            "/echo-json", data=b"null", content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.is_json)
        self.assertIsNone(response.get_json())
        self.assertEqual(response.data.strip(), b"null")

    def test_empty_json_containers(self):
        for value in ({}, []):
            with self.subTest(value=value):
                response = self.client.post("/echo-json", json=value)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), value)

    def test_empty_or_malformed_json_returns_400(self):
        for body in (b"", b'{"id":'):
            with self.subTest(body=body):
                response = self.client.post(
                    "/echo-json", data=body, content_type="application/json"
                )
                self.assertEqual(response.status_code, 400)

    def test_wrong_json_content_type_returns_415(self):
        response = self.client.post("/echo-json", data=b"{}", content_type="text/plain")
        self.assertEqual(response.status_code, 415)

    def test_request_body_size_limit(self):
        self.app.config["MAX_CONTENT_LENGTH"] = 4

        @self.app.post("/echo-bytes")
        def echo_bytes():
            return flask.request.get_data()

        at_limit = self.client.post("/echo-bytes", data=b"1234")
        self.assertEqual(at_limit.status_code, 200)
        self.assertEqual(at_limit.data, b"1234")
        over_limit = self.client.post("/echo-bytes", data=b"12345")
        self.assertEqual(over_limit.status_code, 413)

    def test_form_and_redirect(self):
        @self.app.post("/lookup")
        def lookup():
            item_id = flask.request.form["id"]
            return flask.redirect(flask.url_for("item", item_id=item_id))

        response = self.client.post("/lookup", data={"id": "7"}, follow_redirects=True)
        self.assertEqual([r.status_code for r in response.history], [303])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"id": 7})

    def test_abort_and_error_handler(self):
        @self.app.errorhandler(400)
        def bad_request(error):
            return {"error": error.description}, 400

        @self.app.get("/invalid")
        def invalid():
            flask.abort(400, description="invalid quantity")

        response = self.client.get("/invalid")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json(), {"error": "invalid quantity"})

    def test_app_context_and_config(self):
        with self.app.app_context():
            self.assertTrue(flask.has_app_context())
            self.assertTrue(flask.current_app.testing)
            self.assertFalse(flask.has_request_context())
        self.assertFalse(flask.has_app_context())

    def test_request_context_and_url_for(self):
        with self.app.test_request_context("/items/8?view=short"):
            self.assertEqual(flask.request.endpoint, "item")
            self.assertEqual(flask.request.view_args, {"item_id": 8})
            self.assertEqual(flask.request.args["view"], "short")
            url = flask.url_for("item", item_id=9, view="full")
            self.assertEqual(url, "/items/9?view=full")
        self.assertFalse(flask.has_request_context())

    def test_blueprint_prefix_and_endpoint(self):
        api = flask.Blueprint("api", __name__)

        @api.get("/status")
        def status():
            return {"endpoint": flask.request.endpoint}

        self.app.register_blueprint(api, url_prefix="/api")
        response = self.client.get("/api/status")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"endpoint": "api.status"})
        self.assertEqual(self.client.get("/status").status_code, 404)

    def test_request_hooks(self):
        @self.app.before_request
        def remember_path():
            flask.g.path = flask.request.path

        @self.app.after_request
        def add_path(response):
            response.headers["X-Path"] = flask.g.path
            return response

        response = self.client.get("/items/5")
        self.assertEqual(response.headers["X-Path"], "/items/5")

    def test_template_autoescape(self):
        with self.app.app_context():
            html = flask.render_template_string("<p>{{ label }}</p>", label="A & B")
        self.assertEqual(html, "<p>A &amp; B</p>")

    # 注册路由、蓝图和错误处理器时的参数错误。
    def test_route_rejects_methods_as_string(self):
        with self.assertRaisesRegex(TypeError, "list of strings"):
            self.app.add_url_rule("/bad", endpoint="bad", methods="GET")

    def test_duplicate_endpoint_cannot_replace_view(self):
        def replacement():
            return "replacement"

        with self.assertRaisesRegex(AssertionError, "existing endpoint.*index"):
            self.app.add_url_rule("/other", endpoint="index", view_func=replacement)
        self.assertEqual(self.client.get("/").get_data(as_text=True), "Hello, World!")

    def test_duplicate_blueprint_name(self):
        original = flask.Blueprint("api", __name__)
        self.app.register_blueprint(original)
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.app.register_blueprint(flask.Blueprint("api", __name__))
        self.assertIs(self.app.blueprints["api"], original)

    def test_error_handler_rejects_unknown_status_code(self):
        with self.assertRaisesRegex(ValueError, "999"):
            self.app.register_error_handler(999, lambda error: "invalid")

    # 在有效请求上下文中验证 URL 构建失败的原因。
    def test_url_for_unknown_endpoint_or_missing_argument(self):
        with self.app.test_request_context("/"):
            # item 已注册，但缺少必填的 item_id。
            for endpoint in ("unknown", "item"):
                with self.subTest(endpoint=endpoint):
                    with self.assertRaises(BuildError) as caught:
                        flask.url_for(endpoint)
                    self.assertEqual(caught.exception.endpoint, endpoint)

    def test_url_for_rejects_scheme_for_internal_url(self):
        with self.app.test_request_context("/"):
            with self.assertRaisesRegex(ValueError, "_external"):
                flask.url_for("index", _scheme="https", _external=False)

    # 请求数据不完整及响应构造错误。
    def test_missing_required_form_field_returns_400(self):
        @self.app.post("/submit")
        def submit():
            return flask.request.form["quantity"]

        response = self.client.post("/submit", data={"item": "pen"})
        self.assertEqual(response.status_code, 400)

    def test_jsonify_rejects_mixed_arguments(self):
        with self.app.app_context():
            with self.assertRaisesRegex(TypeError, "args or kwargs"):
                flask.jsonify("pen", quantity=2)

    def test_invalid_response_tuple_length(self):
        for value in (("body",), ("body", 200, {}, "extra")):
            with self.subTest(length=len(value)):
                with self.assertRaisesRegex(TypeError, "response tuple"):
                    self.app.make_response(value)

    def test_view_cannot_return_only_a_status_code(self):
        @self.app.get("/bad-response")
        def bad_response():
            return 200

        with self.assertRaisesRegex(TypeError, r"valid response.*\bint\b"):
            self.client.get("/bad-response")


class Ex05ComposeTests(unittest.TestCase):
    def setUp(self):
        self.client = ex05_compose.app.test_client()

    def read_report(self):
        with self.client.get("/reports/stock.csv") as response:
            self.assertEqual(response.status_code, 200)
            text = response.data.decode("utf-8")
            return list(csv.reader(io.StringIO(text, newline="")))

    def test_csv_download_headers(self):
        with self.client.get("/reports/stock.csv") as response:
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.mimetype, "text/csv")
            self.assertEqual(
                response.headers["Content-Disposition"],
                "attachment; filename=stock.csv",
            )

    def test_csv_columns_and_stock_rows(self):
        self.assertEqual(
            self.read_report(),
            [
                ["sku", "name", "available"],
                ["notebook", "笔记本, A5", "5"],
                ["pen", "黑色签字笔", "12"],
            ],
        )

    def test_empty_stock_keeps_header(self):
        with patch.object(ex05_compose, "STOCK", []):
            self.assertEqual(self.read_report(), [["sku", "name", "available"]])

    def test_quotes_and_newlines_stay_in_one_field(self):
        name = '套装 "A"\n钢笔, 笔记本'
        with patch.object(ex05_compose, "STOCK", [("kit", name, 0)]):
            self.assertEqual(self.read_report()[1:], [["kit", name, "0"]])


class Ex06OptionsTests(unittest.TestCase):
    def setUp(self):
        self.client = ex06_options.app.test_client()

    def test_get_and_head_work_on_all_routes(self):
        for path in ("/auto", "/disabled", "/custom"):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {"available": 5})
                head = self.client.head(path)
                self.assertEqual(head.status_code, 200)
                self.assertEqual(head.data, b"")

    def test_automatic_options(self):
        response = self.client.options("/auto")
        self.assertEqual(response.status_code, 200)
        self.assertCountEqual(response.allow, ["GET", "HEAD", "OPTIONS"])
        self.assertNotIn("X-API-Version", response.headers)
        self.assertEqual(response.data, b"")

    def test_disabled_options(self):
        response = self.client.options("/disabled")
        self.assertEqual(response.status_code, 405)
        self.assertCountEqual(response.allow, ["GET", "HEAD"])
        self.assertNotIn("X-API-Version", response.headers)

    def test_custom_options(self):
        response = self.client.options("/custom")
        self.assertEqual(response.status_code, 204)
        self.assertCountEqual(response.allow, ["GET", "HEAD", "OPTIONS"])
        self.assertEqual(response.headers["X-API-Version"], "1")
        self.assertEqual(response.data, b"")


class Ex07UnicodeTests(unittest.TestCase):
    def test_echo_preserves_text(self):
        cases = {
            "empty": "",
            "ascii": "Flask 123",
            "chinese": "你好，世界！",
            "emoji": "🍵",
            "precomposed": "Caf\u00e9",
            "combining": "Cafe\u0301",
            "literal_escape": r"\u4e2d",
            "mixed": '中文 "Flask"\n🍵 Cafe\u0301',
        }
        for ensure_ascii in (True, False):
            client = ex07_unicode.create_app(ensure_ascii=ensure_ascii).test_client()
            for case, text in cases.items():
                with self.subTest(case=case, ensure_ascii=ensure_ascii):
                    payload = {"text": text}
                    response = client.post("/echo", json=payload)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, "application/json")
                    self.assertEqual(response.get_json(), payload)

    def test_response_unicode_escaping(self):
        # 固定请求体的 UTF-8 字节，单独比较两种响应编码。
        body = '{"text":"中🍵"}'.encode("utf-8")
        for ensure_ascii, expected in (
            (True, r'"\u4e2d\ud83c\udf75"'),
            (False, '"中🍵"'),
        ):
            with self.subTest(ensure_ascii=ensure_ascii):
                app = ex07_unicode.create_app(ensure_ascii=ensure_ascii)
                response = app.test_client().post(
                    "/echo", data=body, content_type="application/json"
                )
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected.encode("utf-8"), response.data)
                self.assertEqual(response.get_json(), {"text": "中🍵"})


if __name__ == "__main__":
    unittest.main()

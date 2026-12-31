"""使用本仓库的 tomli 测试公开 API。"""

from contextlib import redirect_stdout
import csv
from datetime import date
from decimal import Decimal
from fractions import Fraction
from io import BytesIO, StringIO
import math
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import tomli
from examples_local import ex05_compose, ex06_options

if Path(tomli.__file__).resolve() != SRC / "tomli" / "__init__.py":
    raise ImportError("测试需要使用本仓库 src/tomli 中的代码")


class TestLoads(unittest.TestCase):
    def test_empty_document(self):
        self.assertEqual(tomli.loads(""), {})

    def test_whitespace_and_comments_only(self):
        self.assertEqual(tomli.loads(" \t\r\n# 注释\r\n  "), {})

    def test_empty_values(self):
        config = tomli.loads('title = ""\nitems = []\noptions = {}')
        self.assertEqual(config, {"title": "", "items": [], "options": {}})

    def test_rejects_none(self):
        with self.assertRaises(TypeError):
            tomli.loads(None)

    def test_rejects_bytes(self):
        with self.assertRaises(TypeError):
            tomli.loads(b"port = 80")

    def test_signed_64_bit_limits(self):
        config = tomli.loads("low = -9223372036854775808\nhigh = 9223372036854775807")
        self.assertEqual(config["low"], -(2**63))
        self.assertEqual(config["high"], 2**63 - 1)

    def test_special_floats(self):
        values = tomli.loads("values = [+inf, -inf, nan]")["values"]
        self.assertEqual(values[:2], [math.inf, -math.inf])
        self.assertTrue(math.isnan(values[2]))

    def test_basic_values(self):
        config = tomli.loads('title = "Demo"\nport = 8080\nenabled = true\nrate = 0.5')
        self.assertEqual(config["title"], "Demo")
        self.assertEqual(config["port"], 8080)
        self.assertIs(config["enabled"], True)
        self.assertIsInstance(config["rate"], float)
        self.assertEqual(config["rate"], 0.5)

    def test_table_and_array(self):
        config = tomli.loads("[server]\nports = [80, 443] # 服务端口")
        self.assertEqual(config, {"server": {"ports": [80, 443]}})

    def test_local_date(self):
        self.assertEqual(tomli.loads("day = 2024-02-29")["day"], date(2024, 2, 29))

    def test_parse_float(self):
        config = tomli.loads("price = 0.10\nquantity = 3", parse_float=Decimal)
        self.assertIsInstance(config["price"], Decimal)
        self.assertEqual(config["price"], Decimal("0.10"))
        self.assertIsInstance(config["quantity"], int)
        self.assertEqual(config["quantity"], 3)


class TestLoad(unittest.TestCase):
    def test_empty_binary_stream(self):
        with BytesIO(b"") as fp:
            self.assertEqual(tomli.load(fp), {})

    def test_invalid_utf8(self):
        with BytesIO(b'title = "\xff"') as fp:
            with self.assertRaises(UnicodeDecodeError):
                tomli.load(fp)

    def test_invalid_toml_in_binary_stream(self):
        with BytesIO(b"[server]\r\nport 80") as fp:
            with self.assertRaises(tomli.TOMLDecodeError) as raised:
                tomli.load(fp)
        self.assertEqual((raised.exception.lineno, raised.exception.colno), (2, 6))

    def test_utf8_binary_stream(self):
        with BytesIO('title = "示例"'.encode("utf-8")) as fp:
            self.assertEqual(tomli.load(fp), {"title": "示例"})

    def test_parse_float(self):
        with BytesIO(b"rate = 0.125") as fp:
            rate = tomli.load(fp, parse_float=Decimal)["rate"]
        self.assertIsInstance(rate, Decimal)
        self.assertEqual(rate, Decimal("0.125"))

    def test_rejects_text_stream(self):
        with StringIO("port = 80") as fp:
            with self.assertRaises(TypeError):
                tomli.load(fp)


class TestParseFloatErrors(unittest.TestCase):
    def test_rejects_container_results(self):
        for result in ([], {}):
            with self.subTest(result=result):
                with self.assertRaises(ValueError) as raised:
                    tomli.loads("rate = 0.5", parse_float=lambda _, r=result: r)
                self.assertIs(type(raised.exception), ValueError)

    def test_propagates_callback_error(self):
        error = OverflowError("数值超出允许范围")

        def reject_float(value):
            raise error

        with self.assertRaises(OverflowError) as raised:
            tomli.loads("rate = 1e500", parse_float=reject_float)
        self.assertIs(raised.exception, error)


class TestTOMLDecodeError(unittest.TestCase):
    def test_unclosed_values(self):
        for text in ('title = "Demo', "ports = [80, 443", "server = {port = 80"):
            with self.subTest(text=text):
                with self.assertRaises(tomli.TOMLDecodeError) as raised:
                    tomli.loads(text)
                self.assertEqual(raised.exception.pos, len(text))

    def test_invalid_string_escapes(self):
        for text in (r's = "\q"', r's = "\uZZZZ"', r's = "\uD800"'):
            with self.subTest(text=text), self.assertRaises(tomli.TOMLDecodeError):
                tomli.loads(text)

    def test_invalid_numbers(self):
        for number in ("01", "1__0", "1.", "1e+"):
            with self.subTest(number=number), self.assertRaises(tomli.TOMLDecodeError):
                tomli.loads(f"value = {number}")

    def test_table_conflicts(self):
        for text in (
            "[server]\n[server]",
            "server = 1\nserver.port = 80",
            "server = {port = 80}\nserver.enabled = true",
        ):
            with self.subTest(text=text), self.assertRaises(tomli.TOMLDecodeError):
                tomli.loads(text)

    def test_missing_or_null_value(self):
        for text in ("value =", "value = null"):
            with self.subTest(text=text), self.assertRaises(tomli.TOMLDecodeError):
                tomli.loads(text)

    def test_february_29_in_non_leap_year(self):
        with self.assertRaises(tomli.TOMLDecodeError):
            tomli.loads("day = 2023-02-29")

    def test_invalid_value_location(self):
        text = "[server]\nport = ?"
        with self.assertRaises(tomli.TOMLDecodeError) as raised:
            tomli.loads(text)
        error = raised.exception
        self.assertIsInstance(error, ValueError)
        self.assertEqual(error.doc, text)
        self.assertEqual(error.pos, text.index("?"))
        self.assertEqual((error.lineno, error.colno), (2, 8))

    def test_duplicate_key(self):
        with self.assertRaises(tomli.TOMLDecodeError):
            tomli.loads("port = 80\nport = 81")


class TestEx05Compose(unittest.TestCase):
    def test_csv_preserves_fields_with_commas(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        output.seek(0)
        self.assertEqual(
            list(csv.reader(output)),
            [["name", "stock"], ["笔记本, A5", "12"], ["铅笔", "30"]],
        )

    def test_configured_column_order_and_delimiter(self):
        config = {
            "export": {"columns": ["stock", "name"], "delimiter": ";"},
            "products": [{"name": "橡皮", "stock": 0}],
        }
        with patch.object(ex05_compose, "tomli") as parser:
            parser.loads.return_value = config
            with redirect_stdout(StringIO()) as output:
                ex05_compose.main()
        self.assertEqual(output.getvalue(), "stock;name\n0;橡皮\n")


class TestEx06Options(unittest.TestCase):
    def test_exact_fractions(self):
        for text, expected in (
            ("0.1_0", Fraction(1, 10)),
            ("2e-1", Fraction(1, 5)),
            ("-1_000.25", Fraction(-4001, 4)),
        ):
            with self.subTest(text=text):
                value = ex06_options.parse_fraction(text)
                self.assertIsInstance(value, Fraction)
                self.assertEqual(value, expected)

    def test_special_values_remain_floats(self):
        for text in ("inf", "+inf", "-inf", "nan", "+nan", "-nan"):
            with self.subTest(text=text):
                value = ex06_options.parse_fraction(text)
                self.assertIsInstance(value, float)
                if text.endswith("nan"):
                    self.assertTrue(math.isnan(value))
                else:
                    self.assertEqual(value, float(text))

    def test_fraction_callback_preserves_integers(self):
        config = tomli.loads(
            "values = [1, 1.0]", parse_float=ex06_options.parse_fraction
        )
        integer, fraction = config["values"]
        self.assertIsInstance(integer, int)
        self.assertIsInstance(fraction, Fraction)
        self.assertEqual(integer, 1)
        self.assertEqual(fraction, Fraction(1, 1))

    def test_example_output(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        self.assertEqual(
            output.getvalue().splitlines(),
            ["权重 1/10 1/5", "权重之和 3/10", "上限 inf", "数量 2 int"],
        )


class TestUnicode(unittest.TestCase):
    def test_quoted_keys(self):
        cases = (
            ('"问候" = "你好"', {"问候": "你好"}),
            (r'"\u95EE\u5019" = "🌍"', {"问候": "🌍"}),
            ('"界面"."标题" = "示例"', {"界面": {"标题": "示例"}}),
            ('"界面.标题" = "示例"', {"界面.标题": "示例"}),
        )
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(tomli.loads(text), expected)
                with BytesIO(text.encode("utf-8")) as fp:
                    self.assertEqual(tomli.load(fp), expected)

    def test_unicode_strings(self):
        cases = (
            ('"你好，世界 🌍"', "你好，世界 🌍"),
            (r'"\u4F60\u597D"', "你好"),
            (r'"\U0001F30D"', "🌍"),
            (r"'\u4F60\u597D'", r"\u4F60\u597D"),
            (r'"\uD7FF\uE000"', "\uD7FF\uE000"),
            (r'"\U0010FFFF"', "\U0010FFFF"),
        )
        for literal, expected in cases:
            with self.subTest(literal=literal):
                self.assertEqual(tomli.loads(f"s = {literal}"), {"s": expected})

    def test_invalid_unicode_syntax(self):
        cases = (
            '问候 = "你好"',       # 中文键缺少引号
            r's = "\u4F6"',       # 转义序列过短
            r's = "\uDFFF"',      # 代理码点
            r's = "\U00110000"',  # 超出 Unicode 范围
        )
        for text in cases:
            with self.subTest(text=text), self.assertRaises(tomli.TOMLDecodeError):
                tomli.loads(text)


if __name__ == "__main__":
    unittest.main()

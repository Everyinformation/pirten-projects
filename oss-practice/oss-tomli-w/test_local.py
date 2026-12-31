"""测试当前项目中 tomli_w 的两个公开写入接口。"""

from contextlib import redirect_stdout
from datetime import time, timezone
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch

if sys.version_info >= (3, 11):
    import tomllib

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
import tomli_w  # noqa: E402

if Path(tomli_w.__file__).resolve() != SRC / "tomli_w" / "__init__.py":
    raise ImportError("未加载当前项目 src 目录中的 tomli_w")


class TestDumps(unittest.TestCase):
    def test_basic_values(self):
        config = {"title": "Demo", "enabled": True, "retries": 3, "delay": 0.5}
        expected = 'title = "Demo"\nenabled = true\nretries = 3\ndelay = 0.5\n'
        self.assertEqual(tomli_w.dumps(config), expected)

    def test_nested_table(self):
        config = {"title": "Demo", "build": {"directory": "public"}}
        expected = 'title = "Demo"\n\n[build]\ndirectory = "public"\n'
        self.assertEqual(tomli_w.dumps(config), expected)

    def test_default_indent(self):
        self.assertEqual(
            tomli_w.dumps({"ports": [8000, 8001]}),
            "ports = [\n    8000,\n    8001,\n]\n",
        )

    def test_custom_indent(self):
        self.assertEqual(
            tomli_w.dumps({"ports": [8000, 8001]}, indent=2),
            "ports = [\n  8000,\n  8001,\n]\n",
        )

    def test_newline_escaped_by_default(self):
        self.assertEqual(tomli_w.dumps({"text": "a\nb"}), 'text = "a\\nb"\n')

    def test_multiline_strings(self):
        self.assertEqual(
            tomli_w.dumps({"text": "a\nb"}, multiline_strings=True),
            'text = """\na\nb"""\n',
        )


class TestDump(unittest.TestCase):
    def test_writes_utf8_and_returns_none(self):
        stream = BytesIO()
        result = tomli_w.dump({"title": "项目手册"}, stream)
        self.assertIsNone(result)
        self.assertEqual(stream.getvalue(), 'title = "项目手册"\n'.encode("utf-8"))

    def test_combined_options(self):
        config = {"text": "a\nb", "ports": [8000, 8001]}
        stream = BytesIO()
        tomli_w.dump(config, stream, indent=2, multiline_strings=True)
        expected = b'text = """\na\nb"""\nports = [\n  8000,\n  8001,\n]\n'
        self.assertEqual(stream.getvalue(), expected)


class TestKeysAndUnicode(unittest.TestCase):
    def test_key_quoting(self):
        cases = [
            ("item_1-A", "item_1-A"),
            ("123", "123"),
            ("", '""'),
            ("two words", '"two words"'),
            ("log.level", '"log.level"'),
            ("提示.打开", '"提示.打开"'),
            ('a"b', '"a\\"b"'),
            ("a\\b", '"a\\\\b"'),
            ("a\nb", '"a\\nb"'),
        ]
        for key, expected_key in cases:
            with self.subTest(key=key):
                # 即使允许多行字符串，键名中的换行仍须转义。
                text = tomli_w.dumps({key: 1}, multiline_strings=True)
                self.assertEqual(text, f"{expected_key} = 1\n")
                if sys.version_info >= (3, 11):
                    self.assertEqual(tomllib.loads(text), {key: 1})

    def test_unicode_round_trip(self):
        cases = [
            ("中文", "你好，世界"),
            ("表情", "🌏"),
            ("组合表情", "👩\u200d💻"),
            ("预组合", "\u00e9"),
            ("分解", "e\u0301"),
        ]
        for key, value in cases:
            with self.subTest(key=key, value=value):
                config = {"界面": {key: value}}
                stream = BytesIO()
                tomli_w.dump(config, stream)
                expected = f'["界面"]\n"{key}" = "{value}"\n'
                self.assertEqual(stream.getvalue(), expected.encode("utf-8"))
                if sys.version_info >= (3, 11):
                    stream.seek(0)
                    self.assertEqual(tomllib.load(stream), config)


class TestEdgeCases(unittest.TestCase):
    def test_empty_document(self):
        self.assertEqual(tomli_w.dumps({}), "")
        stream = BytesIO()
        tomli_w.dump({}, stream)
        self.assertEqual(stream.getvalue(), b"")

    def test_empty_key_and_string(self):
        self.assertEqual(tomli_w.dumps({"": ""}), '"" = ""\n')

    def test_empty_array_and_table(self):
        config = {"items": [], "options": {}}
        self.assertEqual(tomli_w.dumps(config), "items = []\n\n[options]\n")

    def test_none_value_rejected(self):
        with self.assertRaises(TypeError):
            tomli_w.dumps({"timeout": None})
        with self.assertRaises(TypeError):
            tomli_w.dump({"timeout": None}, BytesIO())

    def test_none_key_rejected(self):
        with self.assertRaises(TypeError):
            tomli_w.dumps({None: "value"})

    def test_signed_64_bit_limits(self):
        config = {"min": -(2**63), "max": 2**63 - 1}
        expected = "min = -9223372036854775808\nmax = 9223372036854775807\n"
        self.assertEqual(tomli_w.dumps(config), expected)

    def test_non_finite_floats(self):
        config = {"pos": float("inf"), "neg": float("-inf"), "nan": float("nan")}
        self.assertEqual(tomli_w.dumps(config), "pos = inf\nneg = -inf\nnan = nan\n")

    def test_control_characters(self):
        self.assertEqual(
            tomli_w.dumps({"text": "\x00\r\n\x7f"}),
            'text = "\\u0000\\r\\n\\u007f"\n',
        )

    def test_zero_indent(self):
        self.assertEqual(tomli_w.dumps({"items": [1]}, indent=0), "items = [\n1,\n]\n")

    def test_negative_indent_rejected(self):
        with self.assertRaises(ValueError):
            tomli_w.dumps({}, indent=-1)
        with self.assertRaises(ValueError):
            tomli_w.dump({}, BytesIO(), indent=-1)


class TestErrorPaths(unittest.TestCase):
    def test_integer_key_in_nested_table(self):
        with self.assertRaisesRegex(TypeError, "Invalid mapping key '42'"):
            tomli_w.dumps({"settings": {42: "value"}})

    def test_bytes_in_array(self):
        with self.assertRaisesRegex(TypeError, "'bytes' is not TOML serializable"):
            tomli_w.dumps({"items": ["valid", b"invalid"]})

    def test_time_with_utc_offset(self):
        with self.assertRaisesRegex(ValueError, "offset times"):
            tomli_w.dumps({"start": time(9, 30, tzinfo=timezone.utc)})

    def test_fractional_indent(self):
        with self.assertRaises(TypeError):
            tomli_w.dumps({"items": [1]}, indent=1.5)

    def test_format_options_are_keyword_only(self):
        with self.assertRaises(TypeError):
            tomli_w.dumps({"text": "a\nb"}, True)
        with self.assertRaises(TypeError):
            tomli_w.dump({"text": "a\nb"}, BytesIO(), True)

    def test_dump_to_text_stream(self):
        with self.assertRaises(TypeError):
            tomli_w.dump({"count": 1}, StringIO())

    def test_dump_to_closed_stream(self):
        stream = BytesIO()
        stream.close()
        with self.assertRaises(ValueError):
            tomli_w.dump({"count": 1}, stream)

    def test_dump_keeps_partial_output_on_error(self):
        stream = BytesIO()
        with self.assertRaisesRegex(TypeError, "'set' is not TOML serializable"):
            tomli_w.dump({"count": 1, "tags": {"invalid"}}, stream)
        # dump 分块写入，后续字段出错时已写入的内容仍然存在。
        self.assertEqual(stream.getvalue(), b"count = 1\n")


def run_example(filename: str) -> str:
    path = SRC.parent / "examples_local" / filename
    output = StringIO()
    # 示例会修改 sys.path，使用副本隔离各次运行。
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
        runpy.run_path(str(path), run_name="__main__")
    return output.getvalue()


@unittest.skipUnless(sys.version_info >= (3, 11), "ex05 需要 Python 3.11+ 的 tomllib")
class TestComposeExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        text = run_example("ex05_compose.py")
        cls.calibration = tomllib.loads(text, parse_float=Decimal)["calibration"]

    def test_gain_preserves_precision(self):
        self.assertEqual(self.calibration["gain"], Decimal("1.0000000000000001"))

    def test_offset_preserves_trailing_zero(self):
        # Decimal 数值相等时，小数位数仍可能不同。
        self.assertEqual(
            self.calibration["offset"].as_tuple(), Decimal("-0.00250").as_tuple()
        )


class TestOptionsExample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        output = run_example("ex06_options.py")
        cls.default, cls.custom = output.removeprefix("--- 默认参数 ---\n").split(
            "\n--- indent=0, multiline_strings=True ---\n"
        )

    def test_array_indentation(self):
        self.assertIn('formats = [\n    "html",\n    "pdf",\n]', self.default)
        self.assertIn('formats = [\n"html",\n"pdf",\n]', self.custom)

    def test_multiline_note_changes_table_layout(self):
        self.assertIn(
            'steps = [\n    { note = "检查配置\\r\\n生成文档" },\n]', self.default
        )
        self.assertIn('[[steps]]\nnote = """\n检查配置\n生成文档"""', self.custom)

    @unittest.skipUnless(sys.version_info >= (3, 11), "读回验证需要 tomllib")
    def test_round_trip_line_endings(self):
        default = tomllib.loads(self.default)
        custom = tomllib.loads(self.custom)
        self.assertEqual(default["steps"][0]["note"], "检查配置\r\n生成文档")
        self.assertEqual(custom["steps"][0]["note"], "检查配置\n生成文档")


if __name__ == "__main__":
    unittest.main()

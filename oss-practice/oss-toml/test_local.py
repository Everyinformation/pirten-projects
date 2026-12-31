"""用 unittest 验证本地 toml 包的读写接口和示例。"""

import json
import math
import sys
import unittest
from collections import OrderedDict
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import toml

# 示例会在导入时修改 sys.path，避免影响其他测试。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class TestTomlStrings(unittest.TestCase):
    def test_loads_table_and_values(self):
        text = """
        [app]
        name = "demo"
        enabled = true
        ports = [8000, 8001]
        timeout = 2.5
        """
        app = toml.loads(text)["app"]
        self.assertEqual(app["name"], "demo")
        self.assertIs(app["enabled"], True)
        self.assertEqual(app["ports"], [8000, 8001])
        self.assertEqual(app["timeout"], 2.5)

    def test_loads_array_of_tables(self):
        text = '[[task]]\nname = "check"\n[[task]]\nname = "build"\n'
        self.assertEqual(toml.loads(text), {
            "task": [{"name": "check"}, {"name": "build"}],
        })

    def test_loads_with_decoder(self):
        decoder = toml.TomlDecoder(_dict=OrderedDict)
        config = toml.loads("[app]\nz = 1\na = 2", decoder=decoder)
        self.assertIsInstance(config, OrderedDict)
        self.assertIsInstance(config["app"], OrderedDict)
        self.assertEqual(list(config["app"]), ["z", "a"])

    def test_dumps_table(self):
        text = toml.dumps({"app": {"enabled": False}})
        self.assertEqual(text, "[app]\nenabled = false\n")

    def test_round_trip_after_edit(self):
        config = toml.loads('[app]\nname = "示例"\nports = [8000]')
        config["app"]["ports"].append(8001)
        restored = toml.loads(toml.dumps(config))
        self.assertEqual(restored, {
            "app": {"name": "示例", "ports": [8000, 8001]},
        })


class TestTomlFiles(unittest.TestCase):
    def test_load_text_stream(self):
        source = StringIO("port = 8000\nenabled = true\n")
        config = toml.load(source, _dict=OrderedDict)
        self.assertIsInstance(config, OrderedDict)
        expected = [("port", 8000), ("enabled", True)]
        self.assertEqual(list(config.items()), expected)

    def test_load_utf8_path(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "app.toml"
            path.write_text('title = "示例"\n', encoding="utf-8")
            self.assertEqual(toml.load(path), {"title": "示例"})

    def test_load_paths_overrides_top_level_keys(self):
        with TemporaryDirectory() as directory:
            base = Path(directory) / "base.toml"
            local = Path(directory) / "local.toml"
            base.write_text(
                'name = "demo"\n[app]\nport = 8000\n', encoding="utf-8"
            )
            local.write_text("[app]\nenabled = true\n", encoding="utf-8")
            config = toml.load([base, local])
            expected = {"name": "demo", "app": {"enabled": True}}
            self.assertEqual(config, expected)

    def test_dump_writes_and_returns_text(self):
        output = StringIO()
        text = toml.dump({"name": "demo"}, output)
        self.assertEqual(text, 'name = "demo"\n')
        self.assertEqual(output.getvalue(), text)

    def test_dump_with_array_separator(self):
        output = StringIO()
        encoder = toml.TomlArraySeparatorEncoder(separator=",\n")
        toml.dump({"ports": [8000, 8001]}, output, encoder=encoder)
        self.assertIn("8000,\n", output.getvalue())
        output.seek(0)
        self.assertEqual(toml.load(output), {"ports": [8000, 8001]})


class TestTomlBoundaries(unittest.TestCase):
    def test_loads_empty_documents(self):
        for text in ("", " \t\n", "# 只有注释\n"):
            with self.subTest(text=text):
                self.assertEqual(toml.loads(text), {})

    def test_dump_empty_document(self):
        output = StringIO()
        self.assertEqual(toml.dump({}, output), "")
        self.assertEqual(output.getvalue(), "")
        output.seek(0)
        self.assertEqual(toml.load(output), {})

    def test_round_trip_empty_values(self):
        config = {"title": "", "ports": [], "app": {}}
        self.assertEqual(toml.loads(toml.dumps(config)), config)

    def test_none_input_rejected(self):
        for reader in (toml.loads, toml.load):
            with self.subTest(reader=reader.__name__):
                with self.assertRaises(TypeError):
                    reader(None)

    def test_dumps_omits_none_but_keeps_zero_and_false(self):
        config = {"missing": None, "count": 0, "enabled": False}
        restored = toml.loads(toml.dumps(config))
        self.assertEqual(restored, {"count": 0, "enabled": False})
        self.assertIs(restored["enabled"], False)
        self.assertIs(type(restored["count"]), int)

    def test_load_empty_path_list(self):
        with self.assertRaises(FileNotFoundError):
            toml.load([])

    def test_missing_value_is_invalid(self):
        with self.assertRaises(toml.TomlDecodeError):
            toml.loads("title = ")

    def test_signed_64_bit_limits(self):
        limits = [-(2**63), 2**63 - 1]
        restored = toml.loads(toml.dumps({"limits": limits}))
        self.assertEqual(restored["limits"], limits)
        for value in restored["limits"]:
            self.assertIs(type(value), int)

    def test_non_finite_floats(self):
        config = toml.loads("values = [+inf, -inf, nan]")
        values = toml.loads(toml.dumps(config))["values"]
        self.assertEqual(values[:2], [math.inf, -math.inf])
        self.assertTrue(math.isnan(values[2]))


class TestTomlErrors(unittest.TestCase):
    def test_loads_rejects_non_text(self):
        for value in (b"port = 8000", 42, {"port": 8000}):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    toml.loads(value)

    def test_duplicate_key_reports_second_definition(self):
        text = "[app]\nport = 8000\nport = 8001"
        with self.assertRaises(toml.TomlDecodeError) as caught:
            toml.loads(text)
        error = caught.exception
        self.assertEqual((error.lineno, error.colno), (3, 1))
        self.assertEqual(error.pos, text.index("port = 8001"))
        self.assertEqual(error.doc, text)

    def test_invalid_strings(self):
        for text in ('name = "unfinished', r'name = "bad\q"'):
            with self.subTest(text=text):
                with self.assertRaises(toml.TomlDecodeError):
                    toml.loads(text)

    def test_invalid_numbers_and_booleans(self):
        for literal in ("01", "1__0", "3.", "True", "FALSE"):
            with self.subTest(literal=literal):
                with self.assertRaises(toml.TomlDecodeError):
                    toml.loads("value = " + literal)

    def test_load_rejects_invalid_table_headers(self):
        for header in ("[app", "[app..server]", "[app]\n[app]"):
            with self.subTest(header=header):
                with self.assertRaises(toml.TomlDecodeError):
                    toml.load(StringIO(header))

    def test_load_missing_file(self):
        with TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.toml"
            with self.assertRaises(FileNotFoundError):
                toml.load(missing)

    def test_load_warns_and_skips_missing_file_in_list(self):
        with TemporaryDirectory() as directory:
            valid = Path(directory) / "app.toml"
            valid.write_text("port = 8000\n", encoding="utf-8")
            missing = Path(directory) / "missing.toml"
            with self.assertWarns(UserWarning):
                config = toml.load([missing, valid])
            self.assertEqual(config, {"port": 8000})

    def test_dumps_rejects_circular_reference(self):
        config = {}
        config["self"] = config
        with self.assertRaisesRegex(ValueError, "Circular reference"):
            toml.dumps(config)

    def test_dump_rejects_binary_stream(self):
        output = BytesIO()
        with self.assertRaises(TypeError):
            toml.dump({"port": 8000}, output)
        self.assertEqual(output.getvalue(), b"")

    def test_invalid_array_separator(self):
        with self.assertRaises(ValueError):
            toml.TomlArraySeparatorEncoder(separator=";")


class TestEx05Compose(unittest.TestCase):
    def test_schedule_crosses_year_and_keeps_offset(self):
        text = ex05_compose.schedule_json(ex05_compose.CONFIG)
        self.assertIn("索引维护", text)
        self.assertEqual(json.loads(text), {
            "title": "索引维护",
            "start": "2026-12-31T23:45:00+08:00",
            "end": "2027-01-01T00:15:00+08:00",
        })

    def test_custom_duration_crosses_into_leap_day(self):
        config = """
        [maintenance]
        title = "备份"
        start = 2024-02-28T23:30:00-03:30
        duration_minutes = 75
        """
        event = json.loads(ex05_compose.schedule_json(config))
        self.assertEqual(event["title"], "备份")
        self.assertEqual(event["end"], "2024-02-29T00:45:00-03:30")

    def test_invalid_schedule_propagates_decode_error(self):
        with self.assertRaises(toml.TomlDecodeError):
            ex05_compose.schedule_json("[maintenance]\nstart = ")


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        output = StringIO()
        with redirect_stdout(output):
            ex06_options.main()
        # 去掉第一行标题，再按第二个标题分隔两份 TOML。
        body = output.getvalue().split("\n", 1)[1]
        self.default, self.preserved = body.split("启用 preserve=True：\n")

    def test_only_inline_table_changes_format(self):
        self.assertIn("[window]", self.default)
        self.assertIn("window = {", self.preserved)
        self.assertIn("[editor]", self.default)
        self.assertIn("[editor]", self.preserved)

    def test_both_outputs_contain_updated_width(self):
        expected = {
            "window": {"width": 1024, "height": 600},
            "editor": {"font_size": 14},
        }
        for text in (self.default, self.preserved):
            with self.subTest(text=text):
                self.assertEqual(toml.loads(text), expected)

    def test_dedicated_encoder_matches_preserve_option(self):
        config = toml.loads(ex06_options.CONFIG)
        config["window"]["width"] = 1024
        encoder = toml.TomlPreserveInlineDictEncoder()
        self.assertEqual(toml.dumps(config, encoder=encoder), self.preserved)


class TestEx07Unicode(unittest.TestCase):
    def test_example_values(self):
        config = toml.loads(ex07_unicode.CONFIG)
        restored = toml.loads(toml.dumps(config))
        cases = {
            "欢迎语": "你好，世界！🌍",
            "转义写法": "你好，世界！🌍",
            "字面量": r"\u4F60",
        }
        for key, expected in cases.items():
            with self.subTest(key=key):
                self.assertEqual(config["界面"][key], expected)
                self.assertEqual(restored["界面"][key], expected)

    def test_quoted_unicode_keys(self):
        for key in ("显示 名称", "菜单.标题", "颜色#1", "图标🌍"):
            with self.subTest(key=key):
                config = toml.loads(f'"{key}" = "示例"')
                self.assertEqual(config, {key: "示例"})
                text = toml.dumps(config)
                self.assertIn(f'"{key}"', text)
                self.assertEqual(toml.loads(text), config)

    def test_unicode_string_forms(self):
        # 原始字符串保留 TOML 输入中的反斜杠，右侧为预期的 Python 值。
        cases = [
            (r'"\u00E9"', "é"),
            (r'"e\u0301"', "e\u0301"),
            (r'"\U0001F30D"', "🌍"),
            (r'"\\u4F60"', r"\u4F60"),
            (r"'\U0001F30D'", r"\U0001F30D"),
        ]
        for literal, expected in cases:
            with self.subTest(literal=literal):
                config = toml.loads("value = " + literal)
                self.assertEqual(config["value"], expected)
                self.assertEqual(toml.loads(toml.dumps(config)), config)

    def test_invalid_unicode_escapes(self):
        # 非十六进制数字、代理码点、超出 Unicode 范围的码点。
        for escape in (r"\uZZZZ", r"\uD800", r"\U00110000"):
            with self.subTest(escape=escape):
                with self.assertRaises(toml.TomlDecodeError):
                    toml.loads(f'value = "{escape}"')


if __name__ == "__main__":
    unittest.main()

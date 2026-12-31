"""使用 unittest 验证当前项目中 iniconfig 的公开接口。"""

import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))

import iniconfig
from examples_local import ex05_compose
from examples_local import ex06_options
from iniconfig import IniConfig
from iniconfig import ParseError

if Path(iniconfig.__file__).resolve() != SRC / "iniconfig" / "__init__.py":
    raise ImportError("测试需要使用当前项目 src/iniconfig 下的源码")


class TestParsing(unittest.TestCase):
    def test_read_utf8_file(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "app.ini"
            path.write_text("[显示]\n主题 = 深色\n", encoding="utf-8")
            config = IniConfig.parse(path)
            self.assertEqual(config.path, str(path))
            self.assertEqual(config.sections, {"显示": {"主题": "深色"}})

    def test_inline_comments(self) -> None:
        data = "[app] # settings\nname = demo # label\nsize: 12 ; points"
        config = IniConfig.parse("app.ini", data=data)
        self.assertEqual(config["app"]["name"], "demo")
        self.assertEqual(config["app"]["size"], "12")

    def test_preserve_inline_comments(self) -> None:
        data = "[theme]\ncolor = #336699"
        config = IniConfig("theme.ini", data=data)
        parsed = IniConfig.parse("theme.ini", data=data, strip_inline_comments=False)
        self.assertEqual(config["theme"]["color"], "#336699")
        self.assertEqual(parsed.sections, config.sections)

    def test_section_whitespace(self) -> None:
        data = "[ app ]\nname = demo"
        default = IniConfig.parse("app.ini", data=data)
        stripped = IniConfig.parse("app.ini", data=data, strip_section_whitespace=True)
        self.assertEqual(default[" app "]["name"], "demo")
        self.assertEqual(stripped["app"]["name"], "demo")

    def test_multiline_value(self) -> None:
        data = "[build]\nsteps =\n    compile\n    test\n    package"
        config = IniConfig.parse("build.ini", data=data)
        self.assertEqual(config["build"]["steps"], "compile\ntest\npackage")

    def test_comment_lines(self) -> None:
        self.assertEqual(iniconfig.COMMENTCHARS, "#;")
        self.assertTrue(iniconfig.iscommentline("  # note"))
        self.assertTrue(iniconfig.iscommentline("; note"))
        self.assertFalse(iniconfig.iscommentline("key = value # note"))

    def test_duplicate_section_reports_location(self) -> None:
        with self.assertRaises(ParseError) as caught:
            IniConfig.parse("app.ini", data="[app]\nname = demo\n[app]")
        error = caught.exception
        self.assertEqual(error.path, "app.ini")
        self.assertEqual(error.lineno, 2)
        self.assertEqual(str(error), "app.ini:3: duplicate section 'app'")


class TestParameterizedParsing(unittest.TestCase):
    def test_multiline_values_and_line_numbers(self) -> None:
        for newline, separator in product(("\n", "\r\n", "\r"), ("=", ":")):
            with self.subTest(newline=newline, separator=separator):
                lines = [
                    "[计划]",
                    f"任务 {separator} 开始=08:30",
                    "    结束=17:00",
                    f"状态 {separator} 启用",
                ]
                section = IniConfig.parse("plan.ini", data=newline.join(lines))["计划"]
                self.assertEqual(section["任务"], "开始=08:30\n结束=17:00")
                self.assertEqual(section["状态"], "启用")
                self.assertEqual(section.lineof("任务"), 2)
                self.assertEqual(section.lineof("状态"), 4)

    def test_inline_comments_on_values_and_continuations(self) -> None:
        for marker, strip in product(("#", ";"), (True, False)):
            with self.subTest(marker=marker, strip_inline_comments=strip):
                data = (
                    "[build]\n"
                    f"steps = compile {marker} first\n"
                    f"    {marker} ignored\n"
                    f"    test {marker} second"
                )
                config = IniConfig.parse(
                    "build.ini", data=data, strip_inline_comments=strip
                )
                expected = (
                    "compile\ntest"
                    if strip
                    else f"compile {marker} first\ntest {marker} second"
                )
                self.assertEqual(config["build"]["steps"], expected)

    def test_section_whitespace_preserves_internal_spaces(self) -> None:
        for padding in (" ", "\t", "\u3000"):
            with self.subTest(padding=padding):
                name = f"{padding}显示 设置{padding}"
                data = f"[{name}]\n主题 = 深色"
                default = IniConfig.parse("ui.ini", data=data)
                trimmed = IniConfig.parse(
                    "ui.ini", data=data, strip_section_whitespace=True
                )
                self.assertEqual(default[name]["主题"], "深色")
                self.assertEqual(trimmed["显示 设置"]["主题"], "深色")


class TestConfigAccess(unittest.TestCase):
    def setUp(self) -> None:
        self.config = IniConfig.parse(
            "app.ini",
            data="""# settings
[ui]
theme = dark
font_size = 12

[app]
name = demo
""",
        )

    def test_section_lookup(self) -> None:
        self.assertIn("ui", self.config)
        self.assertNotIn("missing", self.config)
        section = self.config["ui"]
        self.assertEqual(section.name, "ui")
        self.assertIs(section.config, self.config)
        self.assertEqual(section["font_size"], "12")

    def test_missing_section_or_key_raises_key_error(self) -> None:
        with self.assertRaises(KeyError):
            self.config["missing"]
        with self.assertRaises(KeyError):
            self.config["ui"]["missing"]

    def test_get_converts_existing_values(self) -> None:
        self.assertEqual(self.config.get("ui", "font_size", convert=int), 12)
        self.assertEqual(self.config["ui"].get("theme", convert=str.upper), "DARK")

    def test_get_returns_defaults_without_conversion(self) -> None:
        self.assertIsNone(self.config.get("ui", "missing"))
        self.assertEqual(self.config.get("missing", "size", default=10), 10)
        result = self.config["ui"].get("size", default="auto", convert=int)
        self.assertEqual(result, "auto")

    def test_sections_follow_file_order(self) -> None:
        self.assertEqual([section.name for section in self.config], ["ui", "app"])

    def test_keys_and_items_follow_file_order(self) -> None:
        section = self.config["ui"]
        self.assertEqual(list(section), ["theme", "font_size"])
        self.assertEqual(list(section.items()), [("theme", "dark"), ("font_size", "12")])

    def test_line_numbers(self) -> None:
        self.assertEqual(self.config.lineof("ui"), 2)
        self.assertEqual(self.config.lineof("ui", "font_size"), 4)
        self.assertEqual(self.config["app"].lineof("name"), 7)
        self.assertIsNone(self.config.lineof("missing"))
        self.assertIsNone(self.config["ui"].lineof("missing"))


class TestBoundaryCases(unittest.TestCase):
    def test_blank_or_comment_only_input(self) -> None:
        for data in ("", " \t\n\n", "# note\n  ; another note\n"):
            with self.subTest(data=data):
                config = IniConfig.parse("empty.ini", data=data)
                self.assertEqual(config.sections, {})
                self.assertEqual(list(config), [])

    def test_none_reads_file_but_empty_string_overrides_it(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "app.ini"
            path.write_text("[app]\nname = demo", encoding="utf-8")
            self.assertEqual(IniConfig.parse(path, data=None)["app"]["name"], "demo")
            self.assertEqual(IniConfig.parse(path, data="").sections, {})

    def test_section_without_entries(self) -> None:
        config = IniConfig.parse("empty.ini", data="[empty]\n[app]\nname = demo")
        self.assertIn("empty", config)
        self.assertEqual(list(config["empty"].items()), [])
        self.assertEqual(config.lineof("empty"), 1)

    def test_empty_value_is_distinct_from_missing_key(self) -> None:
        section = IniConfig.parse("app.ini", data="[app]\nname =\n")["app"]
        self.assertEqual(section.get("name", default="fallback"), "")
        self.assertEqual(section.get("name", convert=len), 0)
        self.assertIsNone(section.get("missing", default=None, convert=len))

    def test_zero_and_negative_values(self) -> None:
        config = IniConfig.parse("limits.ini", data="[limits]\nmin = -1\nmax = 0")
        self.assertEqual(config.get("limits", "min", convert=int), -1)
        self.assertEqual(config.get("limits", "max", default=10, convert=int), 0)

    def test_long_value_without_final_newline(self) -> None:
        value = "长" * 100_000
        config = IniConfig.parse("long.ini", data=f"[text]\nbody = {value}")
        self.assertEqual(config["text"]["body"], value)

    def test_bom_and_mixed_line_endings(self) -> None:
        data = "\ufeff[app]\r\nname = demo\rsize = 12\n"
        config = IniConfig.parse("app.ini", data=data)
        self.assertEqual(config["app"]["name"], "demo")
        self.assertEqual(config["app"]["size"], "12")
        self.assertEqual(config.lineof("app", "size"), 3)

    def test_empty_section_name_rejected_after_trimming(self) -> None:
        for header in ("[]", "[ \t]", "[\u3000]"):
            with self.subTest(header=header):
                with self.assertRaisesRegex(ParseError, "empty section name"):
                    IniConfig.parse(
                        "app.ini", data=header, strip_section_whitespace=True
                    )

    def test_key_before_section(self) -> None:
        with self.assertRaisesRegex(ParseError, "no section header defined"):
            IniConfig.parse("app.ini", data="name = demo\n[app]")

    def test_duplicate_key_on_last_line(self) -> None:
        with self.assertRaisesRegex(ParseError, "duplicate name 'size'") as caught:
            IniConfig.parse("app.ini", data="[ui]\nsize = 12\nsize = 16")
        self.assertEqual(caught.exception.lineno, 2)


class TestErrorPaths(unittest.TestCase):
    def test_entry_without_separator(self) -> None:
        with self.assertRaises(ParseError) as caught:
            IniConfig.parse("bad.ini", data="[app]\n# note\nsize 12")
        self.assertEqual(caught.exception.msg, "unexpected line: 'size 12'")
        self.assertEqual(caught.exception.lineno, 2)

    def test_unclosed_initial_section_header(self) -> None:
        with self.assertRaises(ParseError) as caught:
            IniConfig.parse("bad.ini", data="[app\nsize = 12")
        self.assertEqual(caught.exception.lineno, 0)
        self.assertEqual(caught.exception.msg, "unexpected value continuation")

    def test_continuation_without_previous_value(self) -> None:
        for prefix in ("", "[app]\n", "[app]\nsize = 12\n[ui]\n"):
            with self.subTest(prefix=prefix):
                with self.assertRaises(ParseError) as caught:
                    IniConfig.parse("bad.ini", data=prefix + "    orphan")
                self.assertEqual(caught.exception.msg, "unexpected value continuation")
                self.assertEqual(caught.exception.lineno, prefix.count("\n"))

    def test_unsupported_line_separators(self) -> None:
        for separator in ("\x0b", "\x0c", "\x85", "\u2028", "\u2029"):
            with self.subTest(separator=separator):
                data = f"[app]\r\nsize = 12{separator}name = demo"
                with self.assertRaises(ParseError) as caught:
                    IniConfig.parse("bad.ini", data=data)
                self.assertEqual(caught.exception.lineno, 1)
                self.assertEqual(
                    caught.exception.msg,
                    f"unexpected line separator U+{ord(separator):04X}",
                )

    def test_trimming_creates_duplicate_section(self) -> None:
        data = "[app]\nsize = 12\n[ app ]"
        self.assertEqual(len(IniConfig.parse("app.ini", data=data).sections), 2)
        with self.assertRaisesRegex(ParseError, "duplicate section 'app'") as caught:
            IniConfig.parse("app.ini", data=data, strip_section_whitespace=True)
        self.assertEqual(caught.exception.lineno, 2)

    def test_invalid_integer_does_not_use_default(self) -> None:
        config = IniConfig.parse("app.ini", data="[app]\nsize = large")
        with self.assertRaises(ValueError):
            config.get("app", "size", default=12, convert=int)

    def test_converter_key_error_is_not_treated_as_missing_key(self) -> None:
        section = IniConfig.parse("app.ini", data="[app]\nmode = unknown")["app"]
        modes = {"light": 0, "dark": 1}
        with self.assertRaises(KeyError) as caught:
            section.get("mode", default=0, convert=modes.__getitem__)
        self.assertEqual(caught.exception.args, ("unknown",))

    def test_missing_file(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.ini"
            with self.assertRaises(FileNotFoundError) as caught:
                IniConfig.parse(path)
            self.assertEqual(caught.exception.filename, str(path))

    def test_invalid_utf8_file(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bad.ini"
            path.write_bytes(b"[app]\nname = \xff")
            with self.assertRaises(UnicodeDecodeError):
                IniConfig.parse(path)


class TestEx05Compose(unittest.TestCase):
    def test_csv_preserves_quoted_commas_and_escaped_quotes(self) -> None:
        columns = ex05_compose.parse_columns('测点, "坐标 (x,y)", "读数 ""A"""')
        self.assertEqual(columns, ["测点", "坐标 (x,y)", '读数 "A"'])

    def test_report_json(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        settings = json.loads(output.getvalue())
        self.assertEqual(settings["title"], "温室监测")
        self.assertEqual(settings["columns"], ["测点", "坐标 (x,y)", "温度 (°C)"])
        self.assertIsInstance(settings["limit"], int)
        self.assertEqual(settings["limit"], 50)

    def test_missing_columns_and_limit_use_defaults(self) -> None:
        config = IniConfig.parse("report.ini", data="[report]\ntitle = 简报")
        with patch.object(IniConfig, "parse", return_value=config):
            with redirect_stdout(StringIO()) as output:
                ex05_compose.main()
        self.assertEqual(
            json.loads(output.getvalue()),
            {"title": "简报", "columns": [], "limit": 100},
        )


class TestEx06Options(unittest.TestCase):
    def test_utf16_file_requires_matching_encoding(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "display.ini"
            path.write_text("[显示]\n主题 = 深色", encoding="utf-16")
            with self.assertRaises(UnicodeDecodeError):
                IniConfig.parse(path)
            config = IniConfig.parse(path, encoding="utf-16")
            self.assertEqual(config["显示"]["主题"], "深色")

    def test_string_data_skips_file_access_and_decoding(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.ini"
            config = IniConfig.parse(path, data="[显示]\n主题 = 浅色", encoding="ascii")
            self.assertEqual(config["显示"]["主题"], "浅色")
            self.assertEqual(config.path, str(path))
            self.assertFalse(path.exists())

    def test_example_continues_after_decode_error(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        error, from_file, from_data = output.getvalue().splitlines()
        self.assertIn("UnicodeDecodeError", error)
        self.assertIn("深色", from_file)
        self.assertIn("浅色", from_data)


if __name__ == "__main__":
    unittest.main()

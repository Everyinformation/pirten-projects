"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import os
import re
import sys
import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unicodedata import normalize
from unittest.mock import patch

import humanfriendly as hf
from humanfriendly.terminal import ansi_strip, ansi_width, ansi_wrap
from humanfriendly.text import tokenize


ROOT = Path(__file__).resolve().parent
if Path(hf.__file__).resolve() != ROOT / "humanfriendly" / "__init__.py":
    raise ImportError("测试需要使用当前项目中的 humanfriendly")

# 示例导入时会调整搜索路径，避免影响其他测试。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class ParserInputTests(unittest.TestCase):
    def test_blank_input(self):
        parsers = (
            (hf.parse_size, hf.InvalidSize),
            (hf.parse_length, hf.InvalidLength),
            (hf.parse_timespan, hf.InvalidTimespan),
            (hf.parse_date, hf.InvalidDate),
        )
        for parse, error in parsers:
            for text in ("", " \t\n"):
                with self.subTest(parser=parse.__name__, text=text):
                    with self.assertRaises(error):
                        parse(text)

    def test_none_input(self):
        # 数量解析器在分词时拒绝 None，日期解析器会将其包装成 InvalidDate。
        for parse in (hf.parse_size, hf.parse_length, hf.parse_timespan):
            with self.subTest(parser=parse.__name__):
                with self.assertRaises(TypeError):
                    parse(None)
        with self.assertRaises(hf.InvalidDate):
            hf.parse_date(None)

    def test_zero_quantities(self):
        self.assertEqual(hf.parse_size("0"), 0)
        self.assertEqual(hf.parse_length("0m"), 0)
        self.assertEqual(hf.parse_timespan("0s"), 0.0)
        self.assertEqual(hf.format_size(0), "0 bytes")
        self.assertEqual(hf.format_length(0), "0 metres")
        self.assertEqual(hf.format_timespan(0), "0 seconds")


class UnicodeInputTests(unittest.TestCase):
    def test_full_width_digits_and_whitespace(self):
        cases = (
            ("１２３", [123], 123),
            ("３２ MiB", [32, "MiB"], 33_554_432),
            ("２\u3000KB", [2, "KB"], 2000),
            ("１.５\u00a0KiB", [1.5, "KiB"], 1536),
        )
        for text, tokens, num_bytes in cases:
            with self.subTest(text=text):
                self.assertEqual(tokenize(text), tokens)
                self.assertEqual(hf.parse_size(text), num_bytes)

    def test_sizes_requiring_nfkc(self):
        cases = (
            ("３２\u3000ＭｉＢ", 33_554_432),
            ("１．５ KiB", 1536),
            ("２ ＫＢ", 2000),
        )
        for text, num_bytes in cases:
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidSize):
                    hf.parse_size(text)
                self.assertEqual(hf.parse_size(normalize("NFKC", text)), num_bytes)

    def test_chinese_units_remain_unsupported_after_nfkc(self):
        for text in ("８ 字节", "５ 千字节", "３２ 兆字节"):
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidSize):
                    hf.parse_size(normalize("NFKC", text))

    def test_ansi_width_counts_code_points(self):
        # 预组合的 é 和带组合重音符的 e 看起来相同，码点数不同。
        for text, width in (("备份完成", 4), ("ＡＢＣ", 3), ("é", 1), ("e\u0301", 2)):
            with self.subTest(text=text):
                styled = ansi_wrap(text, color="green")
                self.assertEqual(ansi_strip(styled), text)
                self.assertEqual(ansi_width(styled), width)


class ErrorPathTests(unittest.TestCase):
    def test_invalid_size(self):
        for text in ("MB", "1 XB", "1.2.3 GB"):
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidSize):
                    hf.parse_size(text)

    def test_malformed_binary_unit_falls_back_to_decimal(self):
        # 当前版本无法精确匹配 KiB!，随后按首字母 K 解释单位。
        self.assertEqual(hf.parse_size("1 KiB!"), 1000)

    def test_invalid_length(self):
        for text in ("cm", "3 ft", "1 m 20 cm"):
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidLength):
                    hf.parse_length(text)

    def test_invalid_timespan(self):
        for text in ("hours", "2 fortnights", "1h 30m"):
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidTimespan):
                    hf.parse_timespan(text)

    def test_malformed_date_or_time(self):
        for text in ("2024/06/15", "2024-06-XX", "2024-06-15 12:xx:45"):
            with self.subTest(text=text):
                with self.assertRaises(hf.InvalidDate):
                    hf.parse_date(text)

    def test_unknown_boolean(self):
        with self.assertRaises(ValueError):
            hf.coerce_boolean("maybe")

    def test_invalid_pattern_type(self):
        with self.assertRaises(ValueError):
            hf.coerce_pattern(42)

    def test_invalid_pattern_syntax(self):
        with self.assertRaises(re.error):
            hf.coerce_pattern("[abc")

    def test_format_timespan_rejects_text(self):
        with self.assertRaises(ValueError):
            hf.format_timespan("90s")

    def test_format_number_rejects_non_numeric_text(self):
        with self.assertRaises(ValueError):
            hf.format_number("twelve")


class SizeTests(unittest.TestCase):
    def test_readme_example(self):
        num_bytes = hf.parse_size("16G")
        self.assertEqual(num_bytes, 16_000_000_000)
        self.assertEqual(hf.format_size(num_bytes), "16 GB")
        self.assertEqual(hf.format_size(num_bytes, binary=True), "14.9 GiB")

    def test_byte_labels(self):
        self.assertEqual(hf.format_size(1), "1 byte")
        self.assertEqual(hf.format_size(42), "42 bytes")

    def test_decimal_and_binary_units(self):
        self.assertEqual(hf.parse_size("1 KB"), 1000)
        self.assertEqual(hf.parse_size("1 KB", binary=True), 1024)
        self.assertEqual(hf.parse_size("1 KiB"), 1024)

    def test_fractional_size(self):
        self.assertEqual(hf.parse_size("1.5 MiB"), 1_572_864)
        self.assertEqual(hf.format_size(1500, keep_width=True), "1.50 KB")

    def test_first_unit_thresholds(self):
        self.assertEqual(hf.format_size(999), "999 bytes")
        self.assertEqual(hf.format_size(1000), "1 KB")
        self.assertEqual(hf.format_size(1023, binary=True), "1023 bytes")
        self.assertEqual(hf.format_size(1024, binary=True), "1 KiB")

    def test_largest_size_units(self):
        self.assertEqual(hf.parse_size("1 YB"), 10**24)
        self.assertEqual(hf.parse_size("1 YiB"), 2**80)
        self.assertEqual(hf.format_size(10**24), "1 YB")
        self.assertEqual(hf.format_size(2**80, binary=True), "1 YiB")

    def test_negative_size(self):
        with self.assertRaises(hf.InvalidSize):
            hf.parse_size("-1 KB")


class TimeTests(unittest.TestCase):
    def test_parse_timespan(self):
        self.assertEqual(hf.parse_timespan("1.5m"), 90.0)
        self.assertEqual(hf.parse_timespan("2 hours"), 7200.0)
        self.assertEqual(hf.parse_timespan("500ms"), 0.5)

    def test_format_timespan(self):
        self.assertEqual(hf.format_timespan(90), "1 minute and 30 seconds")

    def test_minute_threshold(self):
        self.assertEqual(hf.format_timespan(59), "59 seconds")
        self.assertEqual(hf.format_timespan(60), "1 minute")
        self.assertEqual(hf.format_timespan(61), "1 minute and 1 second")

    def test_one_nanosecond(self):
        self.assertEqual(hf.parse_timespan("1ns"), 1e-9)
        self.assertEqual(hf.format_timespan(1e-9, detailed=True), "1 nanosecond")

    def test_timedelta(self):
        duration = timedelta(minutes=2, milliseconds=500)
        self.assertEqual(hf.coerce_seconds(duration), 120.5)
        self.assertEqual(hf.format_timespan(duration), "2 minutes and 0.5 seconds")

    def test_limit_units(self):
        self.assertEqual(hf.format_timespan(3723.5, max_units=2), "1 hour and 2 minutes")

    def test_detailed_timespan(self):
        self.assertEqual(
            hf.format_timespan(3723.5, detailed=True, max_units=2),
            "1 hour, 2 minutes, 3 seconds and 500 milliseconds",
        )

    def test_parse_date(self):
        self.assertEqual(hf.parse_date("2024-06-15"), (2024, 6, 15, 0, 0, 0))
        self.assertEqual(hf.parse_date("2024-06-15 12:30:45"), (2024, 6, 15, 12, 30, 45))

    def test_timer(self):
        # 固定时钟，避免实际等待或依赖运行速度。
        with patch("time.time", return_value=190.0):
            timer = hf.Timer(start_time=100.0)
            self.assertEqual(timer.elapsed_time, 90.0)
            self.assertEqual(str(timer), "1 minute and 30 seconds")


class LengthAndNumberTests(unittest.TestCase):
    def test_parse_length(self):
        self.assertAlmostEqual(hf.parse_length("15.3 cm"), 0.153)
        self.assertEqual(hf.parse_length("2 km"), 2000)

    def test_format_length(self):
        self.assertEqual(hf.format_length(0.004), "4 mm")
        self.assertEqual(hf.format_length(1500), "1.5 km")

    def test_one_nanometre(self):
        self.assertEqual(hf.parse_length("1 nm"), 1e-9)
        self.assertEqual(hf.format_length(1e-9), "1 nm")

    def test_negative_number_without_decimals(self):
        self.assertEqual(hf.format_number(-1234.99, num_decimals=0), "-1,234")

    def test_format_number(self):
        self.assertEqual(hf.format_number(1234567), "1,234,567")
        self.assertEqual(hf.format_number(1234.567, num_decimals=2), "1,234.56")

    def test_round_number(self):
        self.assertEqual(hf.round_number(1.567), "1.57")
        self.assertEqual(hf.round_number(1.5, keep_width=True), "1.50")


class ConversionTests(unittest.TestCase):
    def test_boolean(self):
        self.assertIs(hf.coerce_boolean(" Yes "), True)
        self.assertIs(hf.coerce_boolean("OFF"), False)

    def test_empty_boolean_values(self):
        for value in ("", " \t", None):
            with self.subTest(value=value):
                self.assertIs(hf.coerce_boolean(value), False)

    def test_none_is_not_a_duration(self):
        with self.assertRaises(ValueError):
            hf.coerce_seconds(None)

    def test_pattern(self):
        pattern = hf.coerce_pattern(r"report-\d+", flags=re.IGNORECASE)
        self.assertIsNotNone(pattern.fullmatch("Report-42"))
        self.assertIs(hf.coerce_pattern(pattern), pattern)

    def test_home_path(self):
        # 仅使用模拟主目录，无需在磁盘上创建文件。
        home = str(ROOT / "sample-home")
        absolute = os.path.join(home, "reports")
        short = os.path.join("~", "reports")
        with patch.object(os, "environ", {"HOME": home, "USERPROFILE": home}):
            self.assertEqual(hf.format_path(absolute), short)
            self.assertEqual(hf.parse_path(short), absolute)


def example_output(main):
    """运行示例入口，按行返回实际输出。"""
    with redirect_stdout(StringIO()) as output:
        main()
    return output.getvalue().splitlines()


class ComposeExampleTests(unittest.TestCase):
    def test_build_summary(self):
        self.assertEqual(example_output(ex05_compose.main), [
            "构建总耗时 2 minutes",
            "每步平均耗时 30 seconds",
            "每步耗时中位数 14.75 seconds",
            "最慢步骤 运行测试（1 minute and 30 seconds）",
        ])

    def test_mixed_units_with_three_steps(self):
        # 先换算为秒，才能识别 0.5m 比 3000ms 更长。
        data = "step,duration\n编译,9s\n验证,0.5m\n打包,3000ms\n"
        with patch.object(ex05_compose, "BUILD_CSV", data):
            self.assertEqual(example_output(ex05_compose.main), [
                "构建总耗时 42 seconds",
                "每步平均耗时 14 seconds",
                "每步耗时中位数 9 seconds",
                "最慢步骤 验证（30 seconds）",
            ])

    def test_invalid_csv_duration(self):
        with patch.object(ex05_compose, "BUILD_CSV", "step,duration\n编译,unknown\n"):
            with self.assertRaises(hf.InvalidTimespan):
                example_output(ex05_compose.main)


class OptionsExampleTests(unittest.TestCase):
    def test_keep_width(self):
        lines = example_output(ex06_options.main)
        self.assertEqual(lines[:2], [
            "默认显示 1 MB, 1.5 MB and 2.25 MB",
            "保留两位小数 1.00 MB, 1.50 MB and 2.25 MB",
        ])

    def test_conjunction_and_serial_comma(self):
        lines = example_output(ex06_options.main)
        self.assertEqual(lines[2:], [
            "改用 or 1.00 MB, 1.50 MB or 2.25 MB",
            "在 or 前加逗号 1.00 MB, 1.50 MB, or 2.25 MB",
        ])


if __name__ == "__main__":
    unittest.main()

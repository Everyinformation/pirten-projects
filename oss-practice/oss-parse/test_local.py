"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import math
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import parse

# 示例脚本会把项目根目录加入搜索路径，导入后恢复原路径。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class TestParse(unittest.TestCase):
    def test_anonymous_and_named_fields(self):
        result = parse.parse("{} items={count:d}", "batch items=12")
        self.assertEqual(result.fixed, ("batch",))
        self.assertEqual(result.named, {"count": 12})
        self.assertEqual(result[0], "batch")
        self.assertEqual(result["count"], 12)
        self.assertEqual(result.spans, {0: (0, 5), "count": (12, 14)})

    def test_requires_full_match(self):
        self.assertIsNone(parse.parse("items={:d}", "log items=12"))
        self.assertIsNone(parse.parse("items={:d}", "items=12 extra"))

    def test_case_sensitivity(self):
        self.assertEqual(parse.parse("items={:d}", "ITEMS=12")[0], 12)
        self.assertIsNone(parse.parse("items={:d}", "ITEMS=12", case_sensitive=True))

    def test_numeric_conversions(self):
        result = parse.parse("{:d} {:f} {:F} {:%}", "-2 1.5 3.14 25%")
        self.assertEqual(result.fixed, (-2, 1.5, Decimal("3.14"), 0.25))
        self.assertIsNone(parse.parse("{:d}", "many"))

    def test_date_conversion(self):
        result = parse.parse("day={day:%Y-%m-%d}", "day=2024-02-29")
        self.assertEqual(result["day"], date(2024, 2, 29))


class TestSearchAndFindall(unittest.TestCase):
    template = "items={count:d}"
    text = "items=3 | items=12 | items=25"

    def test_search_returns_first_match(self):
        result = parse.search(self.template, "log: " + self.text)
        self.assertEqual(result["count"], 3)

    def test_search_respects_bounds(self):
        start = self.text.index("items=12")
        stop = self.text.index("items=25")
        result = parse.search(self.template, self.text, pos=start, endpos=stop)
        self.assertEqual(result["count"], 12)
        self.assertIsNone(parse.search("items=25", self.text, endpos=stop))

    def test_findall_yields_matches_in_order(self):
        matches = parse.findall(self.template, self.text)
        self.assertIs(iter(matches), matches)
        self.assertEqual([m["count"] for m in matches], [3, 12, 25])

    def test_findall_without_matches(self):
        self.assertEqual(list(parse.findall(self.template, "items=none")), [])


class TestParserAndConverters(unittest.TestCase):
    def test_reuse_compiled_parser(self):
        parser = parse.compile("id={:d}", case_sensitive=True)
        self.assertEqual(parser.parse("id=7")[0], 7)
        self.assertIsNone(parser.parse("ID=7"))
        self.assertEqual(parser.search("log id=8")[0], 8)
        self.assertEqual([m[0] for m in parser.findall("id=9 id=10")], [9, 10])

    def test_custom_type_with_pattern(self):
        @parse.with_pattern(r"yes|no")
        def yes_no(text):
            return text.lower() == "yes"

        parser = parse.compile("ready={flag:YesNo}", extra_types={"YesNo": yes_no})
        self.assertIs(parser.parse("ready=YES")["flag"], True)
        self.assertIs(parser.parse("ready=no")["flag"], False)
        self.assertIsNone(parser.parse("ready=maybe"))

    def test_deferred_conversion(self):
        calls = []

        def to_number(text):
            calls.append(text)
            return int(text)

        match = parse.parse(
            "{:Number}", "42", extra_types={"Number": to_number}, evaluate_result=False
        )
        self.assertEqual(calls, [])
        self.assertEqual(match.evaluate_result()[0], 42)
        self.assertEqual(calls, ["42"])


class TestEdgeCases(unittest.TestCase):
    def test_empty_template_matches_empty_input(self):
        result = parse.parse("", "")
        self.assertEqual(result.fixed, ())
        self.assertEqual(result.named, {})
        self.assertEqual(result.spans, {})

    def test_required_field_rejects_empty_input(self):
        self.assertIsNone(parse.parse("{}", ""))
        self.assertIsNone(parse.search("{}", ""))
        self.assertEqual(list(parse.findall("{}", "")), [])

    def test_none_input_raises_type_error(self):
        for operation in (parse.parse, parse.search, parse.findall):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(TypeError):
                    operation("{}", None)

    def test_empty_search_range(self):
        parser = parse.compile("id={:d}")
        text = "id=1 id=2"
        start = text.index("id=2")
        self.assertIsNone(parser.search(text, pos=start, endpos=start))
        self.assertEqual(list(parser.findall(text, pos=start, endpos=start)), [])

    def test_zero_and_large_integers(self):
        for value in (0, 10**100, -(10**100)):
            with self.subTest(value=value):
                number = parse.parse("{:d}", str(value))[0]
                self.assertIsInstance(number, int)
                self.assertEqual(number, value)

    def test_special_float_values(self):
        result = parse.parse("{:f} {:f} {:f}", "inf -inf nan")
        self.assertEqual(result[:2], (math.inf, -math.inf))
        self.assertTrue(math.isnan(result[2]))

    def test_invalid_leap_day_raises_value_error(self):
        with self.assertRaises(ValueError):
            parse.parse("{:%Y-%m-%d}", "2023-02-29")

    def test_literal_braces_around_zero(self):
        result = parse.parse("{{items={count:d}}}", "{items=0}")
        self.assertEqual(result["count"], 0)
        self.assertEqual(result.spans["count"], (7, 8))


class TestErrorPaths(unittest.TestCase):
    def test_unknown_field_type(self):
        with self.assertRaisesRegex(ValueError, "UnknownType"):
            parse.compile("{item:UnknownType}")

    def test_conflicting_types_for_repeated_name(self):
        with self.assertRaises(parse.RepeatedNameError):
            parse.compile("{item:d}/{item:w}")

    def test_conflicting_values_for_repeated_name(self):
        parser = parse.compile("{item:d}/{item:d}")
        self.assertEqual(parser.parse("12/12")["item"], 12)
        self.assertIsNone(parser.parse("12/13"))

    def test_malformed_date_does_not_match(self):
        parser = parse.compile("day={day:%Y-%m-%d}")
        text = "day=2024/02/29"
        self.assertIsNone(parser.parse(text))
        self.assertIsNone(parser.search(text))
        self.assertEqual(list(parser.findall(text)), [])

    def test_invalid_timezone_offsets(self):
        for offset, part in (("+24:00", "hour"), ("-00:60", "minute")):
            with self.subTest(offset=offset):
                with self.assertRaisesRegex(ValueError, f"timezone {part}"):
                    parse.parse("{:tt}", f"12:00 {offset}")

    def test_custom_converter_error_can_be_deferred(self):
        parser = parse.compile("qty={qty:Number}", extra_types={"Number": int})
        with self.assertRaises(ValueError):
            parser.parse("qty=many")
        match = parser.parse("qty=many", evaluate_result=False)
        with self.assertRaises(ValueError):
            match.evaluate_result()

    def test_findall_raises_when_invalid_time_is_reached(self):
        matches = parse.findall("at={:tt}", "at=12:00 at=25:00")
        self.assertEqual(next(matches)[0].hour, 12)
        with self.assertRaises(ValueError):
            next(matches)

    def test_missing_result_fields(self):
        result = parse.parse("{} items={count:d}", "batch items=12")
        with self.assertRaises(IndexError):
            _ = result[1]
        with self.assertRaises(KeyError):
            _ = result["missing"]


class TestEx05Compose(unittest.TestCase):
    def test_sample_order_totals(self):
        totals = ex05_compose.count_items(StringIO(ex05_compose.ORDERS))
        self.assertEqual(totals.most_common(), [("铅笔", 5), ("笔记本", 3), ("橡皮", 2)])
        self.assertEqual(sum(totals.values()), 10)

    def test_repeated_items_within_and_across_orders(self):
        orders = 'order_id,items\nA,"尺子×12, 尺子×2"\nB,"尺子×3, 画笔×4"\n'
        totals = ex05_compose.count_items(StringIO(orders))
        self.assertEqual(totals, {"尺子": 17, "画笔": 4})

    def test_empty_and_unmatched_items_are_ignored(self):
        orders = 'order_id,items\nA,\nB,"尺子×?, 画笔×2"\n'
        self.assertEqual(ex05_compose.count_items(StringIO(orders)), {"画笔": 2})


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        # 解析器在 main() 内创建，保留实际实例以便用其他输入验证转换。
        compile_parser = parse.compile

        def capture_parser(*args, **kwargs):
            self.parser = compile_parser(*args, **kwargs)
            return self.parser

        output = StringIO()
        with patch.object(parse, "compile", capture_parser), redirect_stdout(output):
            ex06_options.main()
        self.output = output.getvalue().splitlines()

    def test_only_last_match_is_evaluated(self):
        self.assertEqual(self.output[0], "匹配 2 条，已调用转换函数 0 次")
        self.assertEqual(self.output[1], "实际转换的时长 ['3s']")
        self.assertEqual(self.output[2], "最后一条记录的延迟为 3000 毫秒，重试 1 次")

    def test_duration_conversion_and_retry_index(self):
        for duration, expected_ms in (("250ms", 250), ("5s", 5000), ("0MS", 0)):
            with self.subTest(duration=duration):
                result = self.parser.parse(f"delay={duration} retries=12")
                self.assertEqual(result["delay"], expected_ms)
                self.assertEqual(result.fixed, (12,))

    def test_invalid_durations_do_not_match(self):
        for duration in ("3", "4min", "ms"):
            with self.subTest(duration=duration):
                self.assertIsNone(self.parser.parse(f"delay={duration} retries=1"))


class TestEx07Unicode(unittest.TestCase):
    def setUp(self):
        self.parser = parse.compile(
            "📦商品：{商品:w}，数量：{数量:数字}",
            extra_types={"数字": ex07_unicode.unicode_integer},
        )

    def test_decimal_digit_forms(self):
        # 输入、期望整数、内置 d 是否也能匹配
        cases = [
            ("0", 0, True),
            ("0012", 12, True),
            ("１２", 12, False),
            ("٣٤", 34, False),
            ("５6", 56, False),
        ]
        for digits, expected, accepts_d in cases:
            with self.subTest(digits=digits):
                result = self.parser.parse(f"📦商品：乌龙茶，数量：{digits}")
                self.assertIsNotNone(result)
                self.assertIsInstance(result["数量"], int)
                self.assertEqual(result["数量"], expected)
                self.assertEqual(parse.parse("{:d}", digits) is not None, accepts_d)

    def test_invalid_quantities(self):
        for quantity in ("", "十二", "²", "１２.５", "-3"):
            with self.subTest(quantity=quantity):
                self.assertIsNone(self.parser.parse(f"📦商品：乌龙茶，数量：{quantity}"))

    def test_spans_preserve_original_text(self):
        cases = [("茶", "０"), ("乌龙茶", "００７"), ("绿茶A", "٣٤")]
        for item, digits in cases:
            with self.subTest(item=item, digits=digits):
                text = f"📦商品：{item}，数量：{digits}"
                result = self.parser.parse(text)
                self.assertIsNotNone(result)
                self.assertEqual(result["商品"], item)
                self.assertEqual(result.spans["商品"], (4, 4 + len(item)))
                start, end = result.spans["数量"]
                self.assertEqual(text[start:end], digits)


if __name__ == "__main__":
    unittest.main()

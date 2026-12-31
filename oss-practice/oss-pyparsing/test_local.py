"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import ast
import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pyparsing as pp


LOCAL_PACKAGE = Path(__file__).resolve().parent / "pyparsing" / "__init__.py"
if Path(pp.__file__).resolve() != LOCAL_PACKAGE:
    raise ImportError("请从项目根目录加载本地 pyparsing")

# 示例脚本会调整导入路径，避免该改动影响其他测试。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class BasicParsingTests(unittest.TestCase):
    def test_sequence_skips_whitespace_and_keeps_literals(self):
        entry = pp.Word(pp.alphas) + "=" + pp.Word(pp.nums)
        for text in ("size=007", "  size = 007  "):
            with self.subTest(text=text):
                result = entry.parse_string(text, parse_all=True)
                self.assertIsInstance(result, pp.ParseResults)
                self.assertEqual(result.as_list(), ["size", "=", "007"])

    def test_word_distinguishes_initial_and_body_characters(self):
        identifier = pp.Word(pp.alphas, pp.alphanums + "_")
        self.assertTrue(identifier.matches("item_2"))
        self.assertFalse(identifier.matches("2_item"))

    def test_parse_string_accepts_prefix_by_default(self):
        digits = pp.Word(pp.nums)
        self.assertEqual(digits.parse_string("12px")[0], "12")
        with self.assertRaises(pp.ParseException) as caught:
            digits.parse_string("12px", parse_all=True)
        self.assertEqual(caught.exception.loc, 2)

    def test_word_requires_at_least_one_character(self):
        with self.assertRaises(pp.ParseException):
            pp.Word(pp.alphas).parse_string("")

    def test_keyword_checks_word_boundary(self):
        self.assertEqual(pp.Literal("for").parse_string("format")[0], "for")
        with self.assertRaises(pp.ParseException):
            pp.Keyword("for").parse_string("format")

    def test_first_match_and_longest_match(self):
        short, long = pp.Literal("<"), pp.Literal("<=")
        self.assertEqual((short | long).parse_string("<=")[0], "<")
        self.assertEqual((short ^ long).parse_string("<=")[0], "<=")


class GrammarTests(unittest.TestCase):
    def test_named_results_and_suppressed_separator(self):
        entry = pp.Word(pp.alphas)("key") + pp.Suppress("=") + pp.Word(pp.nums)("value")
        result = entry.parse_string("size = 007", parse_all=True)
        self.assertEqual(result.as_list(), ["size", "007"])
        self.assertEqual(result.as_dict(), {"key": "size", "value": "007"})
        self.assertEqual(result["key"], "size")
        self.assertEqual(result.value, "007")

    def test_optional_unit_with_default(self):
        length = pp.common.integer + pp.Opt(pp.one_of("cm mm"), default="mm")
        for text, unit in (("5", "mm"), ("5cm", "cm")):
            with self.subTest(text=text):
                result = length.parse_string(text, parse_all=True)
                self.assertEqual(result.as_list(), [5, unit])

    def test_repeated_groups_keep_pairs_together(self):
        pair = pp.Group(pp.Word(pp.alphas) + pp.Suppress("=") + pp.common.integer)
        result = pp.OneOrMore(pair).parse_string("x=1 y=2", parse_all=True)
        self.assertEqual(result.as_list(), [["x", 1], ["y", 2]])

    def test_delimited_list_limits_and_trailing_comma(self):
        coords = pp.DelimitedList(
            pp.common.signed_integer, min=2, max=3, allow_trailing_delim=True
        )
        result = coords.parse_string("-3, 4, 5,", parse_all=True)
        self.assertEqual(result.as_list(), [-3, 4, 5])
        self.assertTrue(coords.matches("1,2"))
        self.assertFalse(coords.matches("1"))
        self.assertFalse(coords.matches("1,2,3,4"))

    def test_quoted_text_preserves_embedded_comment_marker(self):
        value = pp.QuotedString('"', esc_quote='""').ignore(pp.python_style_comment)
        result = value.parse_string('"蓝色 #1 ""A""" # 注释', parse_all=True)
        self.assertEqual(result[0], '蓝色 #1 "A"')

    def test_parse_action_converts_before_condition(self):
        number = pp.Word(pp.nums).set_parse_action(pp.token_map(int))
        positive = number.copy().add_condition(lambda tokens: tokens[0] > 0)
        self.assertEqual(positive.parse_string("007", parse_all=True)[0], 7)
        with self.assertRaises(pp.ParseException):
            positive.parse_string("0", parse_all=True)
        self.assertEqual(number.parse_string("0", parse_all=True)[0], 0)


class TextProcessingTests(unittest.TestCase):
    def test_search_string_collects_matches(self):
        result = pp.common.integer.search_string("x=12 y=3")
        self.assertEqual(result.as_list(), [[12], [3]])

    def test_scan_string_reports_positions(self):
        matches = pp.Word(pp.nums).scan_string("x=12 y=3")
        spans = [(tokens[0], start, end) for tokens, start, end in matches]
        self.assertEqual(spans, [("12", 2, 4), ("3", 7, 8)])

    def test_transform_string_replaces_only_whole_keywords(self):
        rule = pp.Keyword("on").set_parse_action(pp.replace_with("true"))
        self.assertEqual(rule.transform_string("online = on"), "online = true")


class EdgeCaseTests(unittest.TestCase):
    def test_repetition_on_empty_or_whitespace_only_input(self):
        word = pp.Word(pp.alphas)
        for text in ("", "   ", "\t\n"):
            with self.subTest(text=text):
                result = pp.ZeroOrMore(word).parse_string(text, parse_all=True)
                self.assertEqual(result.as_list(), [])
                with self.assertRaises(pp.ParseException):
                    pp.OneOrMore(word).parse_string(text, parse_all=True)

    def test_none_is_not_a_string(self):
        # 当前版本在匹配前调用输入的 expandtabs()。
        with self.assertRaises(AttributeError):
            pp.Word(pp.nums).parse_string(None)

    def test_optional_none_default_is_distinct_from_zero(self):
        quantity = pp.Opt(pp.common.integer("qty"), default=None)
        missing = quantity.parse_string("", parse_all=True)
        self.assertIn("qty", missing)
        self.assertIsNone(missing["qty"])
        self.assertEqual(quantity.parse_string("0", parse_all=True)["qty"], 0)

    def test_empty_quoted_value_and_unterminated_quote(self):
        value = pp.QuotedString('"')
        self.assertEqual(value.parse_string('""', parse_all=True).as_list(), [""])
        with self.assertRaises(pp.ParseException):
            value.parse_string('"unfinished', parse_all=True)

    def test_word_length_bounds_are_inclusive(self):
        code = pp.Word(pp.nums, min=2, max=4)
        self.assertFalse(code.matches("1"))
        self.assertTrue(code.matches("12"))
        self.assertTrue(code.matches("1234"))
        self.assertFalse(code.matches("12345"))

    def test_invalid_word_parameters(self):
        with self.assertRaises(ValueError):
            pp.Word("")
        with self.assertRaises(ValueError):
            pp.Word(pp.nums, min=0)
        with self.assertRaises(ValueError):
            pp.Word(pp.nums, min=4, max=2)

    def test_long_digit_string_preserves_leading_zeros(self):
        text = "0" * 10_000 + "1"
        result = pp.Word(pp.nums).parse_string(text, parse_all=True)
        self.assertEqual(result.as_list(), [text])

    def test_values_outside_signed_64_bit_range(self):
        integer = pp.common.signed_integer
        for value in (-(2**63) - 1, 2**63):
            with self.subTest(value=value):
                result = integer.parse_string(str(value), parse_all=True)
                self.assertEqual(result[0], value)

    def test_trailing_delimiter_does_not_allow_missing_items(self):
        numbers = pp.DelimitedList(pp.common.integer, allow_trailing_delim=True)
        self.assertTrue(numbers.matches("1,2,"))
        for text in (",1", "1,,2", "1,2,,"):
            with self.subTest(text=text):
                with self.assertRaises(pp.ParseException):
                    numbers.parse_string(text, parse_all=True)

    def test_error_location_after_newline(self):
        with self.assertRaises(pp.ParseException) as caught:
            pp.Word(pp.nums).parse_string("12\n  extra", parse_all=True)
        error = caught.exception
        self.assertEqual((error.loc, error.lineno, error.col), (5, 2, 3))


class ErrorPathTests(unittest.TestCase):
    def test_invalid_assignment_points_to_first_bad_token(self):
        entry = pp.Word(pp.alphas) + pp.Suppress("=") + pp.common.integer
        for text, loc in (("size: 12", 4), ("size = large", 7), ("size =", 6)):
            with self.subTest(text=text):
                with self.assertRaises(pp.ParseException) as caught:
                    entry.parse_string(text, parse_all=True)
                self.assertEqual(caught.exception.loc, loc)
                self.assertFalse(entry.matches(text))

    def test_failed_condition_reports_custom_message(self):
        percent = pp.common.integer.copy().add_condition(
            lambda tokens: tokens[0] <= 100, message="百分比不能超过 100"
        )
        with self.assertRaises(pp.ParseException) as caught:
            percent.parse_string("101", parse_all=True)
        self.assertEqual(caught.exception.msg, "百分比不能超过 100")

    def test_fatal_condition_stops_alternative_matching(self):
        positive = pp.common.integer.copy().add_condition(
            lambda tokens: tokens[0] > 0, fatal=True
        )
        # 第二个分支能匹配 0，但致命错误会阻止尝试该分支。
        choice = positive | pp.Literal("0")
        with self.assertRaises(pp.ParseFatalException):
            choice.parse_string("0", parse_all=True)

    def test_committed_sequence_raises_syntax_error(self):
        entry = pp.Keyword("size") + "=" - pp.common.integer
        with self.assertRaises(pp.ParseSyntaxException) as caught:
            entry.parse_string("size=bad", parse_all=True)
        self.assertEqual(caught.exception.loc, 5)

    def test_invalid_octal_digit_propagates_conversion_error(self):
        octal = pp.Word(pp.nums).set_parse_action(pp.token_map(int, 8))
        with self.assertRaises(ValueError):
            octal.parse_string("18", parse_all=True)

    def test_non_callable_parse_action_is_rejected(self):
        with self.assertRaises(TypeError):
            pp.Word(pp.nums).set_parse_action("int")

    def test_missing_result_name_raises_or_returns_default(self):
        result = pp.Word(pp.alphas)("key").parse_string("size", parse_all=True)
        with self.assertRaises(KeyError):
            result["value"]
        self.assertEqual(result.get("value", 0), 0)

    def test_no_matches_produce_empty_results_and_unchanged_text(self):
        digits = pp.Word(pp.nums).set_parse_action(pp.replace_with("#"))
        text = "size = large"
        self.assertEqual(digits.search_string(text).as_list(), [])
        self.assertEqual(list(digits.scan_string(text)), [])
        self.assertEqual(digits.transform_string(text), text)

    def test_run_tests_records_failure_and_continues(self):
        success, cases = pp.common.integer.run_tests(
            ["bad", "12"], print_results=False
        )
        self.assertFalse(success)
        self.assertIsInstance(cases[0][1], pp.ParseException)
        self.assertEqual(cases[1][1].as_list(), [12])


class Ex05ComposeTests(unittest.TestCase):
    def test_delivery_across_new_year(self):
        info = ex05_compose.delivery_info('"A4 复印纸" 2027-12-30 +3d')
        self.assertEqual(
            info,
            {
                "商品": "A4 复印纸",
                "下单日期": "2027-12-30",
                "运输天数": 3,
                "预计到货日期": "2028-01-02",
            },
        )

    def test_leap_day_and_same_day_delivery(self):
        for days, expected in ((0, "2028-02-28"), (1, "2028-02-29"), (2, "2028-03-01")):
            with self.subTest(days=days):
                info = ex05_compose.delivery_info(f'"中性笔" 2028-02-28 +{days}d')
                self.assertEqual(info["预计到货日期"], expected)

    def test_invalid_order_is_rejected(self):
        for text in (
            '"纸" 2027-02-29 +1d',
            '"纸" 2028-02-29 +1',
            '"纸" 2028-02-29 +1d extra',
        ):
            with self.subTest(text=text):
                with self.assertRaises(pp.ParseException):
                    ex05_compose.delivery_info(text)

    def test_main_outputs_json_in_order(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        orders = json.loads(output.getvalue())
        self.assertEqual(
            [(item["商品"], item["运输天数"]) for item in orders],
            [("A4 复印纸", 3), ("中性笔", 2)],
        )


class Ex06OptionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 三种扫描都在 main 中执行，从示例输出读取实际匹配文本和区间。
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        cls.results = {}
        for line in output.getvalue().splitlines()[1:]:
            label, spans = line.split(" -> ", 1)
            cls.results[label] = ast.literal_eval(spans)

    def test_default_scan_skips_overlapping_triples(self):
        self.assertEqual(self.results["默认扫描"], [("123", 0, 3), ("678", 6, 9)])

    def test_overlapping_triples_do_not_cross_separator(self):
        self.assertEqual(
            self.results["overlap=True"],
            [
                ("123", 0, 3),
                ("234", 1, 4),
                ("345", 2, 5),
                ("678", 6, 9),
                ("789", 7, 10),
            ],
        )

    def test_max_matches_limits_overlapping_scan(self):
        self.assertEqual(
            self.results["overlap=True, max_matches=2"],
            [("123", 0, 3), ("234", 1, 4)],
        )


if __name__ == "__main__":
    unittest.main()

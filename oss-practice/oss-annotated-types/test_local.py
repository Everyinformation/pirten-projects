"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import math
import sys
import unittest
from contextlib import redirect_stdout
from datetime import UTC, datetime, tzinfo
from io import StringIO
from pathlib import Path
from typing import Annotated, get_args, get_type_hints
from unicodedata import normalize
from unittest.mock import patch

import annotated_types as at

# 示例脚本会把项目根目录插入 sys.path，限制该改动只在导入期间生效。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose as ex05, ex06_options as ex06, ex07_unicode as ex07


def setUpModule() -> None:
    source = Path(__file__).resolve().parent / "annotated_types" / "__init__.py"
    if Path(at.__file__).resolve() != source:
        raise ImportError("测试需要使用当前项目中的 annotated_types")


class TestBasicUsage(unittest.TestCase):
    def test_read_annotated_metadata(self):
        class Item:
            count: Annotated[int, at.Gt(0), at.Le(10)]

        self.assertIs(get_type_hints(Item)["count"], int)
        hint = get_type_hints(Item, include_extras=True)["count"]
        self.assertEqual(get_args(hint), (int, at.Gt(0), at.Le(10)))

    def test_annotation_does_not_validate_assignment(self):
        count: Annotated[int, at.Gt(0)] = 0
        self.assertEqual(count, 0)

    def test_single_bounds(self):
        for bound, field in [(at.Gt, "gt"), (at.Ge, "ge"), (at.Lt, "lt"), (at.Le, "le")]:
            with self.subTest(bound=bound.__name__):
                metadata = bound(4)
                self.assertIsInstance(metadata, at.BaseMetadata)
                self.assertEqual(getattr(metadata, field), 4)

    def test_multiple_of_with_interval(self):
        quantity = Annotated[int, at.Interval(ge=12, le=120), at.MultipleOf(12)]
        _, limits, packing = get_args(quantity)
        self.assertEqual(packing.multiple_of, 12)
        # 应用端按整数取余的方式解释 MultipleOf。
        orders = [0, 12, 18, 24, 120, 132]
        accepted = [n for n in orders if limits.ge <= n <= limits.le and n % packing.multiple_of == 0]
        self.assertEqual(accepted, [12, 24, 120])

    def test_timezone_options(self):
        for tz in (None, ..., UTC, "Europe/London"):
            with self.subTest(tz=tz):
                self.assertEqual(at.Timezone(tz).tz, tz)

    def test_unit(self):
        _, unit = get_args(Annotated[float, at.Unit("m/s")])
        self.assertEqual(unit.unit, "m/s")

    def test_documentation(self):
        info = at.doc("订货数量")
        self.assertIsInstance(info, at.DocInfo)
        self.assertEqual(info.documentation, "订货数量")


class TestGroupedMetadata(unittest.TestCase):
    def test_interval_expands_mixed_bounds(self):
        interval = at.Interval(gt=4, le=10)
        self.assertIsInstance(interval, at.GroupedMetadata)
        self.assertEqual(list(interval), [at.Gt(4), at.Le(10)])
        self.assertEqual(list(at.Interval(ge=0, lt=5)), [at.Ge(0), at.Lt(5)])

    def test_interval_omits_unset_bounds(self):
        self.assertEqual(list(at.Interval()), [])
        self.assertEqual(list(at.Interval(gt=0)), [at.Gt(0)])

    def test_interval_omits_none_but_keeps_empty_string(self):
        interval = at.Interval(gt=None, ge="", lt="z", le=None)
        self.assertEqual(list(interval), [at.Ge(""), at.Lt("z")])

    def test_interval_preserves_large_integer_bounds(self):
        limit = 10**100 + 1
        self.assertEqual(list(at.Interval(gt=-limit, le=limit)), [at.Gt(-limit), at.Le(limit)])

    def test_interval_with_equal_inclusive_bounds(self):
        lower, upper = at.Interval(ge=0, le=0)
        self.assertEqual([v for v in (-1, 0, 1) if lower.ge <= v <= upper.le], [0])

    def test_interval_requires_keywords(self):
        with self.assertRaises(TypeError):
            at.Interval(1, 5)

    def test_length_expands_both_bounds(self):
        length = at.Len(3, 5)
        self.assertIsInstance(length, at.GroupedMetadata)
        self.assertEqual(list(length), [at.MinLen(3), at.MaxLen(5)])

    def test_optional_length_bounds(self):
        self.assertEqual(list(at.Len()), [])
        self.assertEqual(list(at.Len(2)), [at.MinLen(2)])
        self.assertEqual(list(at.Len(0, 0)), [at.MaxLen(0)])

    def test_length_zero_limit_versus_no_limit(self):
        self.assertEqual(list(at.Len(max_length=None)), [])
        (limit,) = at.Len(max_length=0)
        for value, expected in [("", True), ([], True), ("a", False), ([0], False)]:
            with self.subTest(value=value):
                self.assertEqual(len(value) <= limit.max_length, expected)


class TestPredicates(unittest.TestCase):
    def test_custom_predicate(self):
        def is_even(value: int) -> bool:
            return value % 2 == 0

        _, predicate = get_args(Annotated[int, at.Predicate(is_even)])
        self.assertIs(predicate.func, is_even)
        self.assertTrue(predicate.func(4))
        self.assertFalse(predicate.func(3))

    def test_string_aliases(self):
        self.assertIs(at.IsDigits, at.IsDigit)
        cases = [
            (at.LowerCase[str], "abc", "Abc"),
            (at.UpperCase[str], "ABC", "Abc"),
            (at.IsDigit[str], "１２３", ""),
            (at.IsAscii[str], "123", "１２３"),
        ]
        for hint, valid, invalid in cases:
            with self.subTest(hint=hint):
                base, predicate = get_args(hint)
                self.assertIs(base, str)
                self.assertTrue(predicate.func(valid))
                self.assertFalse(predicate.func(invalid))

    def test_empty_string_predicates(self):
        cases = [
            (at.LowerCase[str], False),
            (at.UpperCase[str], False),
            (at.IsDigit[str], False),
            (at.IsAscii[str], True),
        ]
        for hint, expected in cases:
            with self.subTest(hint=hint):
                _, predicate = get_args(hint)
                self.assertIs(predicate.func(""), expected)

    def test_digit_predicate_called_with_none(self):
        _, predicate = get_args(at.IsDigit[str])
        # 这里直接调用底层字符串方法，异常由该方法抛出。
        with self.assertRaises(TypeError):
            predicate.func(None)

    def test_extreme_finite_floats(self):
        _, finite = get_args(at.IsFinite[float])
        _, infinite = get_args(at.IsInfinite[float])
        for value in (sys.float_info.max, -sys.float_info.max, math.ulp(0.0), -0.0):
            with self.subTest(value=value):
                self.assertTrue(finite.func(value))
                self.assertFalse(infinite.func(value))

    def test_numeric_aliases_and_negation(self):
        values = (1.5, math.inf, -math.inf, math.nan)
        cases = [
            (at.IsFinite[float], at.IsNotFinite[float], [True, False, False, False]),
            (at.IsInfinite[float], at.IsNotInfinite[float], [False, True, True, False]),
            (at.IsNan[float], at.IsNotNan[float], [False, False, False, True]),
        ]
        for positive, negative, expected in cases:
            with self.subTest(hint=positive):
                _, check = get_args(positive)
                _, inverse = get_args(negative)
                self.assertEqual([check.func(v) for v in values], expected)
                self.assertEqual([inverse.func(v) for v in values], [not result for result in expected])


class TestErrorPaths(unittest.TestCase):
    def test_missing_required_argument(self):
        for metadata in (at.Gt, at.MinLen, at.MultipleOf, at.Predicate, at.Timezone):
            with self.subTest(metadata=metadata.__name__):
                with self.assertRaises(TypeError):
                    metadata()

    def test_interval_rejects_unknown_keyword(self):
        with self.assertRaises(TypeError):
            at.Interval(minimum=1)

    def test_group_requires_iterator(self):
        with self.assertRaisesRegex(TypeError, "__iter__"):

            class MissingIterator(at.GroupedMetadata):
                pass

    def test_invalid_min_length_fails_during_expansion(self):
        # 构造时只保存参数，迭代时才会将下限与 0 比较。
        length = at.Len(min_length="3")
        with self.assertRaises(TypeError):
            list(length)

    def test_reversed_bounds_are_preserved(self):
        # 矛盾的上下界仍会原样展开，调用方负责判断约束能否同时满足。
        self.assertEqual(list(at.Interval(ge=10, le=2)), [at.Ge(10), at.Le(2)])
        self.assertEqual(list(at.Len(5, 2)), [at.MinLen(5), at.MaxLen(2)])

    def test_invalid_multiple_fails_during_modulo(self):
        # 异常来自调用方的取余操作。
        for divisor, error in [(0, ZeroDivisionError), ("3", TypeError)]:
            with self.subTest(divisor=divisor):
                constraint = at.MultipleOf(divisor)
                with self.assertRaises(error):
                    _ = 12 % constraint.multiple_of

    def test_digit_predicate_returns_false_for_malformed_strings(self):
        _, predicate = get_args(at.IsDigit[str])
        for value in ("-12", "1.2", "1 2", "12a"):
            with self.subTest(value=value):
                self.assertIs(predicate.func(value), False)

    def test_negated_predicate_propagates_type_error(self):
        _, predicate = get_args(at.IsNotFinite[float])
        with self.assertRaises(TypeError):
            predicate.func("NaN")


class TestEx05Humidity(unittest.TestCase):
    def test_accepts_fraction_and_inclusive_limits(self):
        for text, expected in [("0", 0.0), ("41.5", 41.5), ("100", 100.0)]:
            with self.subTest(text=text):
                result = ex05.parse_humidity(text)
                self.assertIsInstance(result, float)
                self.assertEqual(result, expected)

    def test_rejects_missing_or_malformed_readings(self):
        for text in ("", "  ", "abc", "50%"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "为空或格式错误"):
                    ex05.parse_humidity(text)

    def test_rejects_non_finite_readings(self):
        for text in ("NaN", "inf", "-inf"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "有限数"):
                    ex05.parse_humidity(text)

    def test_rejects_readings_outside_limits(self):
        for text in ("-0.01", "100.01"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "超出"):
                    ex05.parse_humidity(text)

    def test_csv_summary_excludes_invalid_samples(self):
        with redirect_stdout(StringIO()) as output:
            ex05.main()
        lines = output.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        for line, sample in zip(lines[:-1], "BCD", strict=True):
            self.assertIn(f"跳过样本 {sample}", line)
        self.assertEqual(lines[-1], "有效样本 3 个，平均相对湿度 53.0%")


class TestEx06Timezone(unittest.TestCase):
    def setUp(self):
        self.naive = datetime(2024, 1, 1, 12)
        self.utc = self.naive.replace(tzinfo=UTC)
        self.jst = self.naive.replace(tzinfo=ex06.JST)
        self.plus_nine = self.naive.replace(tzinfo=ex06.PLUS_NINE)

    def test_none_matches_only_naive_datetimes(self):
        rule = at.Timezone(None)
        self.assertTrue(ex06.matches(self.naive, rule))
        self.assertFalse(ex06.matches(self.utc, rule))

    def test_ellipsis_accepts_any_aware_datetime(self):
        rule = at.Timezone(...)
        self.assertFalse(ex06.matches(self.naive, rule))
        self.assertTrue(ex06.matches(self.utc, rule))
        self.assertTrue(ex06.matches(self.jst, rule))

    def test_name_distinguishes_zones_with_the_same_offset(self):
        rule = at.Timezone("JST")
        self.assertTrue(ex06.matches(self.jst, rule))
        self.assertFalse(ex06.matches(self.plus_nine, rule))
        self.assertFalse(ex06.matches(self.naive, rule))

    def test_fixed_offset_matches_even_when_names_differ(self):
        rule = at.Timezone(ex06.PLUS_NINE)
        self.assertTrue(ex06.matches(self.jst, rule))
        self.assertTrue(ex06.matches(self.plus_nine, rule))
        self.assertFalse(ex06.matches(self.utc, rule))

    def test_tzinfo_without_offset_is_naive(self):
        class NoOffset(tzinfo):
            def utcoffset(self, dt):
                return None

        value = self.naive.replace(tzinfo=NoOffset())
        self.assertTrue(ex06.matches(value, at.Timezone(None)))
        self.assertFalse(ex06.matches(value, at.Timezone(...)))


class TestEx07Unicode(unittest.TestCase):
    def test_two_code_points_before_and_after_nfc(self):
        _, length = get_args(ex07.TwoCodePoints)
        # 原始文本、NFC 文本、规范化前后是否满足 Len(2, 2)。
        cases = [
            ("中", "中", False, False),
            ("中文", "中文", True, True),
            ("中文名", "中文名", False, False),
            ("ma\u0304", "mā", False, True),
            ("lu\u0308\u0300", "lǜ", False, True),
            ("a\u0301", "á", True, False),
        ]
        for text, expected_nfc, before, after in cases:
            with self.subTest(text=ascii(text)):
                normalized = normalize("NFC", text)
                self.assertEqual(normalized, expected_nfc)
                self.assertEqual(length.min_length <= len(text) <= length.max_length, before)
                self.assertEqual(length.min_length <= len(normalized) <= length.max_length, after)

    def test_digit_and_ascii_predicates(self):
        _, digit = get_args(at.IsDigit[str])
        _, ascii_only = get_args(at.IsAscii[str])
        cases = [
            ("12", True, True),
            ("１２", True, False),
            ("1２", True, False),
            ("١٢", True, False),
            ("²", True, False),
            ("一二", False, False),
            ("½", False, False),
            ("A1", False, True),
        ]
        for text, expected_digit, expected_ascii in cases:
            with self.subTest(text=text):
                self.assertIs(digit.func(text), expected_digit)
                self.assertIs(ascii_only.func(text), expected_ascii)


if __name__ == "__main__":
    unittest.main()

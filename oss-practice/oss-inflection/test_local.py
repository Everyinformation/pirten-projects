"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import json
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

import inflection

# 示例会向 sys.path 插入项目目录，测试中只让它修改副本。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local.ex05_compose import inventory_to_json


class TestNouns(unittest.TestCase):
    def test_pluralize_regular(self) -> None:
        self.assertEqual(inflection.pluralize("book"), "books")

    def test_singularize_regular(self) -> None:
        self.assertEqual(inflection.singularize("categories"), "category")

    def test_pluralize_irregular(self) -> None:
        self.assertEqual(inflection.pluralize("child"), "children")

    def test_singularize_irregular(self) -> None:
        self.assertEqual(inflection.singularize("children"), "child")

    def test_sheep_keeps_same_form(self) -> None:
        self.assertEqual(inflection.pluralize("sheep"), "sheep")
        self.assertEqual(inflection.singularize("sheep"), "sheep")


class TestNaming(unittest.TestCase):
    def test_camelize_upper_camel_case(self) -> None:
        self.assertEqual(inflection.camelize("device_type"), "DeviceType")

    def test_camelize_lower_camel_case(self) -> None:
        result = inflection.camelize("device_type", uppercase_first_letter=False)
        self.assertEqual(result, "deviceType")

    def test_underscore(self) -> None:
        self.assertEqual(inflection.underscore("DeviceType"), "device_type")

    def test_dasherize(self) -> None:
        self.assertEqual(inflection.dasherize("device_type"), "device-type")

    def test_tableize_model_name(self) -> None:
        self.assertEqual(inflection.tableize("ProductCategory"), "product_categories")


class TestTextFormatting(unittest.TestCase):
    def test_humanize_foreign_key(self) -> None:
        self.assertEqual(inflection.humanize("parent_category_id"), "Parent category")

    def test_titleize(self) -> None:
        self.assertEqual(inflection.titleize("ProductCategory"), "Product Category")

    def test_transliterate(self) -> None:
        self.assertEqual(inflection.transliterate("café"), "cafe")

    def test_parameterize_default_separator(self) -> None:
        self.assertEqual(inflection.parameterize("Café & Tea Menu!"), "cafe-tea-menu")

    def test_parameterize_custom_separator(self) -> None:
        result = inflection.parameterize("Café & Tea Menu!", separator="_")
        self.assertEqual(result, "cafe_tea_menu")

    def test_parameterize_without_separator(self) -> None:
        result = inflection.parameterize("Café & Tea Menu!", separator="")
        self.assertEqual(result, "cafeteamenu")


class TestOrdinals(unittest.TestCase):
    def test_ordinal_suffix(self) -> None:
        self.assertEqual(inflection.ordinal(21), "st")
        self.assertEqual(inflection.ordinal(11), "th")

    def test_ordinalize_number(self) -> None:
        self.assertEqual(inflection.ordinalize(22), "22nd")
        self.assertEqual(inflection.ordinalize(23), "23rd")


class TestEdgeCases(unittest.TestCase):
    def test_empty_string(self) -> None:
        for transform in (
            inflection.pluralize,
            inflection.singularize,
            inflection.camelize,
            inflection.underscore,
            inflection.dasherize,
            inflection.tableize,
            inflection.humanize,
            inflection.titleize,
            inflection.transliterate,
            inflection.parameterize,
        ):
            with self.subTest(function=transform.__name__):
                self.assertEqual(transform(""), "")
        self.assertEqual(inflection.camelize("", uppercase_first_letter=False), "")

    def test_pluralize_returns_none_for_none(self) -> None:
        # 当前实现会直接返回假值，尽管类型标注只接受字符串。
        self.assertIsNone(inflection.pluralize(None))  # type: ignore[arg-type]

    def test_other_transforms_reject_none(self) -> None:
        for transform in (inflection.singularize, inflection.underscore, inflection.parameterize):
            with self.subTest(function=transform.__name__), self.assertRaises(TypeError):
                transform(None)  # type: ignore[arg-type]

    def test_parameterize_no_usable_characters(self) -> None:
        for text in (" \t\n", "!!!", "中文"):
            with self.subTest(text=text):
                self.assertEqual(inflection.parameterize(text), "")

    def test_parameterize_trims_and_collapses_separators(self) -> None:
        self.assertEqual(inflection.parameterize("---Café---Tea---"), "cafe-tea")

    def test_underscore_long_acronym(self) -> None:
        self.assertEqual(inflection.underscore("A" * 10_000 + "Type"), "a" * 10_000 + "_type")

    def test_ordinalize_zero(self) -> None:
        self.assertEqual(inflection.ordinalize(0), "0th")

    def test_ordinalize_negative_numbers(self) -> None:
        self.assertEqual(inflection.ordinalize(-21), "-21st")
        self.assertEqual(inflection.ordinalize(-112), "-112th")

    def test_ordinal_teen_exceptions(self) -> None:
        for number in (111, 112, 113):
            with self.subTest(number=number):
                self.assertEqual(inflection.ordinal(number), "th")

    def test_ordinalize_large_integer(self) -> None:
        number = 10**100 + 23
        self.assertEqual(inflection.ordinalize(number), f"{number}rd")


class TestInvalidInputs(unittest.TestCase):
    """记录超出类型标注的输入在当前版本中的实际行为。"""

    def test_pluralize_returns_integer_zero_unchanged(self) -> None:
        result = inflection.pluralize(0)  # type: ignore[arg-type]
        self.assertIs(type(result), int)
        self.assertEqual(result, 0)

    def test_pluralize_rejects_nonzero_integer(self) -> None:
        with self.assertRaises(AttributeError):
            inflection.pluralize(42)  # type: ignore[arg-type]

    def test_camelize_rejects_integer(self) -> None:
        with self.assertRaises(TypeError):
            inflection.camelize(123)  # type: ignore[arg-type]

    def test_dasherize_rejects_integer(self) -> None:
        with self.assertRaises(AttributeError):
            inflection.dasherize(123)  # type: ignore[arg-type]

    def test_text_functions_reject_bytes(self) -> None:
        for transform in (
            inflection.singularize,
            inflection.underscore,
            inflection.transliterate,
            inflection.parameterize,
        ):
            with self.subTest(function=transform.__name__), self.assertRaises(TypeError):
                transform(b"DeviceTypes")  # type: ignore[arg-type]

    def test_parameterize_rejects_integer_separator(self) -> None:
        with self.assertRaises(TypeError):
            inflection.parameterize("two words", separator=3)  # type: ignore[arg-type]

    def test_ordinal_rejects_nonnumeric_string(self) -> None:
        with self.assertRaises(ValueError):
            inflection.ordinal("first")  # type: ignore[arg-type]

    def test_ordinal_rejects_nan(self) -> None:
        with self.assertRaises(ValueError):
            inflection.ordinal(float("nan"))  # type: ignore[arg-type]

    def test_ordinalize_rejects_infinity(self) -> None:
        for number in (float("inf"), float("-inf")):
            with self.subTest(number=number), self.assertRaises(OverflowError):
                inflection.ordinalize(number)  # type: ignore[arg-type]

    def test_ordinalize_rejects_none(self) -> None:
        with self.assertRaises(TypeError):
            inflection.ordinalize(None)  # type: ignore[arg-type]


class TestEx05Compose(unittest.TestCase):
    def test_normalizes_headers_and_preserves_product_codes(self) -> None:
        csv_text = 'ProductCode,productName,stock-count\n001,陶瓷杯,12\n002,"笔记本, A5",0\n'
        items = json.loads(inventory_to_json(csv_text))
        self.assertEqual(items, [
            {"product_code": "001", "product_name": "陶瓷杯", "stock_count": 12},
            {"product_code": "002", "product_name": "笔记本, A5", "stock_count": 0},
        ])
        for item in items:
            self.assertIs(type(item["stock_count"]), int)

    def test_empty_inventory(self) -> None:
        for csv_text in ("", "ProductCode,productName,stock-count\n"):
            with self.subTest(csv_text=csv_text):
                self.assertEqual(json.loads(inventory_to_json(csv_text)), [])

    def test_invalid_stock_count(self) -> None:
        with self.assertRaises(ValueError):
            inventory_to_json("ProductCode,stock-count\n003,unknown\n")


class TestEx06Options(unittest.TestCase):
    def test_multichar_separator_trims_both_ends(self) -> None:
        result = inflection.parameterize("!!Tea / Coffee!!", separator="::")
        self.assertEqual(result, "tea::coffee")

    def test_dot_is_literal_and_preserves_underscores(self) -> None:
        result = inflection.parameterize("API Product_List", separator=".")
        self.assertEqual(result, "api.product_list")

    def test_backslash_is_not_a_group_reference(self) -> None:
        result = inflection.parameterize("One Two Three", separator=r"\1")
        self.assertEqual(result, r"one\1two\1three")

    def test_example_output(self) -> None:
        output = StringIO()
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
            runpy.run_module("examples_local.ex06_options", run_name="__main__")
        self.assertEqual(output.getvalue().splitlines(), [
            "text = '!!API v2 / Product_List!!'",
            "separator='::' -> api::v2::product_list",
            "separator='.' -> api.v2.product_list",
            r"separator='\\1' -> api\1v2\1product_list",
        ])


class TestEx07Unicode(unittest.TestCase):
    # 每行依次为原文、ASCII 转换结果和默认分隔符生成的 URL 短串。
    text_cases = (
        ("商品目录", "", ""),
        ("Café 中文 Menu", "Cafe  Menu", "cafe-menu"),
        ("Cafe\u0301 Menu", "Cafe Menu", "cafe-menu"),
        ("红茶Ａ１２", "A12", "a12"),
        ("绿茶Ａ１２", "A12", "a12"),
        ("Tea🍵Time", "TeaTime", "teatime"),
    )

    def test_transliterate(self) -> None:
        for text, expected_ascii, _ in self.text_cases:
            with self.subTest(text=text):
                self.assertEqual(inflection.transliterate(text), expected_ascii)

    def test_parameterize(self) -> None:
        for text, _, expected_slug in self.text_cases:
            with self.subTest(text=text):
                self.assertEqual(inflection.parameterize(text), expected_slug)

    def test_underscore(self) -> None:
        cases = (
            ("商品目录", "商品目录"),
            ("商品ItemCount", "商品item_count"),
            ("商品-HTTPServer", "商品_http_server"),
            ("库存2Count", "库存2_count"),
        )
        for field, expected in cases:
            with self.subTest(field=field):
                self.assertEqual(inflection.underscore(field), expected)


if __name__ == "__main__":
    unittest.main()

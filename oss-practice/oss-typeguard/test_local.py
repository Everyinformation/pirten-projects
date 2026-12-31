"""Typeguard 核心 API 的本地测试。运行命令为 python3 -m unittest -v test_local。"""

import sys
import unittest
import warnings
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from typing import Annotated, ForwardRef, Literal, TypedDict
from unittest.mock import Mock, patch

SRC = Path(__file__).resolve().parent / "src"
# 两个示例导入时都会修改 sys.path，在副本上操作以免影响其他测试。
with patch.object(sys, "path", [str(SRC), str(SRC.parent), *sys.path]):
    import typeguard as tg
    from examples_local import ex05_compose, ex06_options

if Path(tg.__file__).resolve() != SRC / "typeguard" / "__init__.py":
    raise ImportError("测试需要使用当前项目的 src/typeguard")


class Item(TypedDict):
    sku: str
    quantity: Annotated[int, tg.NoBool]


class CheckTypeTests(unittest.TestCase):
    def test_returns_original_object(self):
        values = [1, 2]
        self.assertIs(tg.check_type(values, list[int]), values)

    def test_mismatch_names_argument(self):
        with self.assertRaisesRegex(tg.TypeCheckError, "quantity"):
            tg.check_type("2", int, argname="quantity")

    def test_optional_accepts_none_and_int(self):
        self.assertIsNone(tg.check_type(None, int | None))
        self.assertEqual(tg.check_type(0, int | None), 0)
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type("0", int | None)

    def test_default_checks_only_first_item(self):
        self.assertEqual(tg.check_type([1, "2"], list[int]), [1, "2"])
        with self.assertRaisesRegex(tg.TypeCheckError, "item 0"):
            tg.check_type(["1", 2], list[int])

    def test_all_items_reports_nested_error(self):
        items = [{"sku": "PEN", "quantity": 2}, {"sku": "BOOK", "quantity": "1"}]
        with self.assertRaisesRegex(tg.TypeCheckError, "quantity.*item 1"):
            tg.check_type(
                items,
                list[Item],
                collection_check_strategy=tg.CollectionCheckStrategy.ALL_ITEMS,
            )

    def test_typed_dict_requires_quantity(self):
        with self.assertRaisesRegex(tg.TypeCheckError, "quantity"):
            tg.check_type({"sku": "PEN"}, Item)

    def test_no_bool_rejects_boolean_quantity(self):
        item = {"sku": "PEN", "quantity": 1}
        self.assertIs(tg.check_type(item, Item), item)
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type({"sku": "PEN", "quantity": True}, Item)

    def test_warn_on_error_preserves_value(self):
        with self.assertWarns(tg.TypeCheckWarning):
            result = tg.check_type("2", int, typecheck_fail_callback=tg.warn_on_error)
        self.assertEqual(result, "2")


class BoundaryTests(unittest.TestCase):
    def test_empty_collections_under_both_strategies(self):
        for strategy in tg.CollectionCheckStrategy:
            for value, annotation in [([], list[int]), ({}, dict[str, int])]:
                with self.subTest(strategy=strategy, annotation=annotation):
                    result = tg.check_type(
                        value, annotation, collection_check_strategy=strategy
                    )
                    self.assertIs(result, value)

    def test_empty_tuple_length_constraints(self):
        self.assertEqual(tg.check_type((), tuple[int, ...]), ())
        self.assertEqual(tg.check_type((), tuple[()]), ())
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type((), tuple[int])
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type((0,), tuple[()])

    def test_empty_and_special_strings(self):
        for text in ("", "\x00", "第一行\n第二行\t✓"):
            with self.subTest(text=text):
                self.assertIs(tg.check_type(text, str), text)
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type(b"", str)

    def test_none_is_distinct_from_other_falsy_values(self):
        self.assertIsNone(tg.check_type(None, None))
        for value in (0, False, "", [], {}):
            with self.subTest(value=value), self.assertRaises(tg.TypeCheckError):
                tg.check_type(value, None)

    def test_none_as_last_list_item(self):
        values = [1, None]
        strategy = tg.CollectionCheckStrategy.ALL_ITEMS
        result = tg.check_type(
            values, list[int | None], collection_check_strategy=strategy
        )
        self.assertIs(result, values)
        with self.assertRaisesRegex(tg.TypeCheckError, "item 1"):
            tg.check_type(values, list[int], collection_check_strategy=strategy)

    def test_zero_literal_excludes_false(self):
        self.assertEqual(tg.check_type(0, Literal[0]), 0)
        with self.assertRaises(tg.TypeCheckError):
            tg.check_type(False, Literal[0])

    def test_integers_beyond_machine_range(self):
        for value in (-(2**1024), 2**1024):
            with self.subTest(value=value):
                self.assertIs(tg.check_type(value, Annotated[int, tg.NoBool]), value)

    def test_nonfinite_floats(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with self.subTest(value=value):
                # NaN 与自身不相等，检查返回的是否为原对象。
                self.assertIs(tg.check_type(value, float), value)
                with self.assertRaises(tg.TypeCheckError):
                    tg.check_type(value, int)


class ErrorPathTests(unittest.TestCase):
    def test_typed_dict_rejects_unexpected_field(self):
        item = {"sku": "PEN", "quantity": 2, "discount": 0}
        with self.assertRaisesRegex(tg.TypeCheckError, "unexpected extra.*discount"):
            tg.check_type(item, Item)

    def test_mapping_distinguishes_invalid_keys_and_values(self):
        with self.assertRaisesRegex(tg.TypeCheckError, "key 42 of stock"):
            tg.check_type({42: 3}, dict[str, int], argname="stock")
        with self.assertRaisesRegex(tg.TypeCheckError, "value of key 'PEN' of stock"):
            tg.check_type({"PEN": "3"}, dict[str, int], argname="stock")

    def test_unresolved_reference_with_error_policy(self):
        with self.assertRaisesRegex(NameError, "UndefinedItemType"):
            tg.check_type(
                {},
                ForwardRef("UndefinedItemType"),
                forward_ref_policy=tg.ForwardRefPolicy.ERROR,
            )

    def test_incompatible_types_and_invalid_annotation(self):
        self.assertIs(tg.is_type_compatible(str, int), False)
        with self.assertRaisesRegex(TypeError, "resolved type annotation"):
            tg.is_type_compatible(42, int)

    def test_failure_callback_preserves_input_by_default(self):
        callback = Mock(return_value=0)
        value = "invalid"
        result = tg.check_type(
            value, int, argname="quantity", typecheck_fail_callback=callback
        )
        self.assertIs(result, value)
        callback.assert_called_once()
        error, memo = callback.call_args.args
        self.assertIsInstance(error, tg.TypeCheckError)
        self.assertIn("quantity", str(error))
        self.assertIsInstance(memo, tg.TypeCheckMemo)

    def test_failure_callback_can_return_falsy_replacements(self):
        for replacement in (0, None):
            with self.subTest(replacement=replacement):
                result = tg.check_type(
                    "invalid",
                    int,
                    typecheck_fail_callback=Mock(return_value=replacement),
                    return_callback_result=True,
                )
                self.assertIs(result, replacement)

    def test_failure_callback_exception_propagates(self):
        failure = ValueError("invalid quantity")
        callback = Mock(side_effect=failure)
        with self.assertRaises(ValueError) as caught:
            tg.check_type("invalid", int, typecheck_fail_callback=callback)
        self.assertIs(caught.exception, failure)

    def test_import_hook_rejects_missing_package_scope(self):
        original = sys.meta_path.copy()
        with self.assertRaisesRegex(ValueError, "explicit package names"):
            with tg.install_import_hook(include_type_checking=True):
                pass
        self.assertEqual(sys.meta_path, original)


@tg.typechecked
def read_quantity(item: dict[str, object]) -> int:
    return item["quantity"]


class FunctionTests(unittest.TestCase):
    def test_typechecked_valid_call(self):
        self.assertEqual(read_quantity({"quantity": 3}), 3)

    def test_typechecked_rejects_argument(self):
        with self.assertRaisesRegex(tg.TypeCheckError, 'argument "item"'):
            read_quantity(None)

    def test_typechecked_rejects_return_value(self):
        with self.assertRaisesRegex(tg.TypeCheckError, "return value"):
            read_quantity({"quantity": "3"})

    def test_manual_argument_check(self):
        def validate(quantity: int) -> bool:
            return tg.check_argument_types()

        self.assertIs(validate(3), True)
        with self.assertRaisesRegex(tg.TypeCheckError, "quantity"):
            validate("3")

    def test_manual_return_check(self):
        def read(value: object) -> int:
            return tg.check_return_type(value)

        self.assertEqual(read(3), 3)
        with self.assertRaisesRegex(tg.TypeCheckError, "return value"):
            read("3")

    def test_suppression_ends_on_context_exit(self):
        item = {"quantity": "3"}
        with tg.suppress_type_checks():
            self.assertEqual(tg.check_type("3", int), "3")
            self.assertEqual(read_quantity(item), "3")

        with self.assertRaises(tg.TypeCheckError):
            tg.check_type("3", int)
        with self.assertRaises(tg.TypeCheckError):
            read_quantity(item)

    def test_import_hook_scope_and_cleanup(self):
        with tg.install_import_hook("shop", ignore_packages=["shop.legacy"]):
            finder = sys.meta_path[0]
            self.assertIsInstance(finder, tg.TypeguardFinder)
            self.assertTrue(finder.should_instrument("shop.orders"))
            self.assertFalse(finder.should_instrument("shop.legacy.orders"))
            self.assertFalse(finder.should_instrument("shopping"))

        self.assertNotIn(finder, sys.meta_path)


class ComposeExampleTests(unittest.TestCase):
    def test_counts_rows_with_quoted_commas(self):
        report = 'task,status\nbuild,passed\n"lint, docs",failed\ntests,passed\n'
        with redirect_stdout(StringIO()) as output:
            counts = ex05_compose.count_results(report)
        self.assertEqual(counts, {"passed": 2, "failed": 1})
        self.assertEqual(output.getvalue(), "")

    def test_skips_unknown_status_and_continues(self):
        report = "task,status\nbuild,passed\ntests,unknown\npackage,failed\n"
        with redirect_stdout(StringIO()) as output:
            counts = ex05_compose.count_results(report)
        self.assertEqual(counts, {"passed": 1, "failed": 1})
        self.assertIn("跳过第 3 行", output.getvalue())
        self.assertIn("unknown", output.getvalue())
        self.assertRegex(output.getvalue(), "TypeCheckError: .*status")

    def test_skips_rows_with_missing_or_extra_columns(self):
        report = "task,status\nbuild\ntests,passed,extra\n"
        with redirect_stdout(StringIO()) as output:
            counts = ex05_compose.count_results(report)
        self.assertEqual(counts, {})
        self.assertEqual(output.getvalue().count("TypeCheckError"), 2)

    def test_empty_report_has_no_results(self):
        for report in ("", "task,status\n"):
            with self.subTest(report=report), redirect_stdout(StringIO()) as output:
                self.assertEqual(ex05_compose.count_results(report), {})
                self.assertEqual(output.getvalue(), "")

    def test_summary_counts_only_valid_rows(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.assertIn("有效记录 3 条，通过 2 条，失败 1 条", output.getvalue())


class OptionsExampleTests(unittest.TestCase):
    def test_forward_reference_policies(self):
        with warnings.catch_warnings(record=True) as escaped:
            warnings.simplefilter("always", tg.TypeHintWarning)
            with redirect_stdout(StringIO()) as output:
                ex06_options.show_forward_refs()
        self.assertEqual(escaped, [])
        text = output.getvalue()
        self.assertRegex(text, "ERROR -> NameError: .*MissingConfig")
        self.assertIn("WARN -> 返回 {}，警告 1 条", text)
        self.assertRegex(text, "TypeHintWarning: .*MissingConfig")
        self.assertIn("IGNORE -> 返回 {}，警告 0 条", text)

    def test_default_retries_reports_error_and_returns_zero(self):
        error = tg.TypeCheckError("invalid retries")
        with redirect_stdout(StringIO()) as output:
            result = ex06_options.default_retries(error, tg.TypeCheckMemo({}, {}))
        self.assertIs(type(result), int)
        self.assertEqual(result, 0)
        self.assertIn(str(error), output.getvalue())

    def test_retry_callback_results_and_valid_input(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.show_retry_counts()
        text = output.getvalue()
        self.assertEqual(text.count("回调收到"), 2)
        self.assertIn("输入 '3'，return_callback_result=False", text)
        self.assertIn("输入 '3'，return_callback_result=True", text)
        self.assertIn("输入 3，return_callback_result=True\n  返回 3", text)
        results = [line.strip() for line in text.splitlines() if "返回" in line]
        self.assertEqual(results, ["返回 '3'", "返回 0", "返回 3"])


if __name__ == "__main__":
    unittest.main()

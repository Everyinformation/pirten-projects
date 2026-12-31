"""本地公开 API 和示例测试。运行方式：python3 -I -B -S test_local.py -v"""

import json
import sys
import unittest
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
from pathlib import Path
from types import ModuleType
from unittest.mock import patch


def load_local_package():
    src = Path(__file__).resolve().parent / "src"
    package = src / "exceptiongroup"
    # 源码未构建时，仅在当前进程补上构建工具生成的版本信息。
    if not (package / "_version.py").is_file():
        version = ModuleType("exceptiongroup._version")
        version.version = "0+local"
        sys.modules.setdefault(version.__name__, version)

    sys.path.insert(0, str(src))
    try:
        import exceptiongroup
    finally:
        sys.path.pop(0)

    if Path(exceptiongroup.__file__).resolve() != package / "__init__.py":
        raise ImportError("未从本项目的 src/exceptiongroup 导入")
    return exceptiongroup


eg = load_local_package()


def load_example(name):
    path = Path(__file__).resolve().parent / "examples_local" / f"{name}.py"
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


ex05 = load_example("ex05_compose")
ex06 = load_example("ex06_options")
ex07 = load_example("ex07_unicode")


class ExceptionGroupTests(unittest.TestCase):
    def test_raise_and_catch_group(self):
        errors = [ValueError("数量无效"), OSError("读取失败")]
        with self.assertRaises(eg.ExceptionGroup) as caught:
            raise eg.ExceptionGroup("导入失败", errors)

        self.assertEqual(caught.exception.message, "导入失败")
        self.assertEqual(caught.exception.exceptions, tuple(errors))

    def test_base_group_selects_exception_group(self):
        group = eg.BaseExceptionGroup("校验失败", [ValueError(), TypeError()])
        self.assertIs(type(group), eg.ExceptionGroup)
        self.assertIsInstance(group, Exception)

    def test_base_group_accepts_keyboard_interrupt(self):
        errors = (ValueError(), KeyboardInterrupt())
        group = eg.BaseExceptionGroup("导入中断", errors)
        self.assertIs(type(group), eg.BaseExceptionGroup)
        self.assertEqual(group.exceptions, errors)
        self.assertNotIsInstance(group, Exception)

    def test_derive_replaces_members(self):
        original = eg.ExceptionGroup("导入失败", [ValueError()])
        replacement = OSError()
        derived = original.derive([replacement])
        self.assertEqual(derived.message, original.message)
        self.assertEqual(derived.exceptions, (replacement,))
        self.assertIsInstance(original.exceptions[0], ValueError)

    def test_subgroup_preserves_nesting(self):
        error = ValueError("数量无效")
        row = eg.ExceptionGroup("第 2 行", [error, TypeError()])
        batch = eg.ExceptionGroup("导入失败", [row, OSError()])

        matched = batch.subgroup(ValueError)
        self.assertEqual(matched.message, batch.message)
        self.assertEqual(len(matched.exceptions), 1)
        self.assertEqual(matched.exceptions[0].message, row.message)
        self.assertEqual(matched.exceptions[0].exceptions, (error,))
        self.assertIsNone(batch.subgroup(KeyError))

    def test_split_partitions_members_and_preserves_notes(self):
        first, second, third = ValueError(), OSError(), TypeError()
        group = eg.ExceptionGroup("导入失败", [first, second, third])
        group.add_note("批次 1")

        matched, rest = group.split((ValueError, TypeError))
        self.assertEqual(matched.exceptions, (first, third))
        self.assertEqual(rest.exceptions, (second,))
        self.assertEqual(matched.__notes__, ["批次 1"])
        self.assertEqual(rest.__notes__, ["批次 1"])


class EdgeCaseTests(unittest.TestCase):
    def test_empty_message_with_one_member_is_valid(self):
        error = ValueError()
        group = eg.ExceptionGroup("", [error])
        self.assertEqual(group.message, "")
        self.assertEqual(group.exceptions, (error,))

    def test_empty_member_sequence_is_rejected(self):
        for members in ([], ()):
            with self.subTest(members=members), self.assertRaises(ValueError):
                eg.ExceptionGroup("空组", members)

    def test_none_message_is_rejected(self):
        with self.assertRaises(TypeError):
            eg.ExceptionGroup(None, [ValueError()])

    def test_none_instead_of_sequence_is_rejected(self):
        with self.assertRaises(TypeError):
            eg.ExceptionGroup("缺少异常序列", None)

    def test_none_inside_sequence_is_rejected(self):
        with self.assertRaises(ValueError):
            eg.ExceptionGroup("非法成员", [ValueError(), None])

    def test_exception_group_rejects_keyboard_interrupt(self):
        with self.assertRaises(TypeError):
            eg.ExceptionGroup("导入中断", [ValueError(), KeyboardInterrupt()])

    def test_split_uses_none_for_empty_partition(self):
        group = eg.ExceptionGroup("校验失败", [ValueError(), TypeError()])
        matched, rest = group.split((ValueError, TypeError))
        self.assertEqual(matched.exceptions, group.exceptions)
        self.assertIsNone(rest)

        matched, rest = group.split(OSError)
        self.assertIsNone(matched)
        self.assertEqual(rest.exceptions, group.exceptions)

    def test_none_filter_is_rejected(self):
        group = eg.ExceptionGroup("校验失败", [ValueError()])
        for method in (group.split, group.subgroup):
            with self.subTest(method=method.__name__), self.assertRaises(TypeError):
                method(None)

    def test_large_split_preserves_every_member_in_order(self):
        errors = [ValueError(i) if i % 2 == 0 else OSError(i) for i in range(10_000)]
        group = eg.ExceptionGroup("批量校验", errors)
        matched, rest = group.split(ValueError)
        self.assertEqual(matched.exceptions, tuple(errors[::2]))
        self.assertEqual(rest.exceptions, tuple(errors[1::2]))

    def test_empty_handler_mapping_propagates_original_group(self):
        group = eg.ExceptionGroup("导入失败", [OSError()])
        with self.assertRaises(eg.ExceptionGroup) as caught:
            with eg.catch({}):
                raise group
        self.assertIs(caught.exception, group)

    def test_catch_rejects_none_mapping_or_handler(self):
        for handlers in (None, {ValueError: None}):
            with self.subTest(handlers=handlers), self.assertRaises(TypeError):
                eg.catch(handlers)

    def test_suppress_without_types_keeps_all_members(self):
        group = eg.ExceptionGroup("导入失败", [ValueError(), OSError()])
        with self.assertRaises(eg.ExceptionGroup) as caught:
            with eg.suppress():
                raise group
        self.assertEqual(caught.exception.exceptions, group.exceptions)


class ErrorPathTests(unittest.TestCase):
    def test_derive_rejects_exception_class_as_member(self):
        error = ValueError("数量无效")
        group = eg.ExceptionGroup("校验失败", [error])
        with self.assertRaises(ValueError):
            group.derive([TypeError])
        self.assertEqual(group.exceptions, (error,))

    def test_invalid_note_leaves_existing_notes_intact(self):
        group = eg.ExceptionGroup("校验失败", [ValueError()])
        group.add_note("第 2 行")
        with self.assertRaises(TypeError):
            group.add_note(42)
        self.assertEqual(group.__notes__, ["第 2 行"])

    def test_filters_reject_tuple_with_non_exception_type(self):
        group = eg.ExceptionGroup("校验失败", [ValueError()])
        for method in (group.subgroup, group.split):
            with self.subTest(method=method.__name__), self.assertRaises(TypeError):
                method((ValueError, str))

    def test_split_propagates_predicate_error(self):
        failure = RuntimeError("筛选失败")

        def predicate(error):
            if isinstance(error, ValueError):
                raise failure
            return False

        group = eg.ExceptionGroup("校验失败", [ValueError()])
        with self.assertRaises(RuntimeError) as caught:
            group.split(predicate)
        self.assertIs(caught.exception, failure)

    def test_catch_rejects_invalid_exception_keys(self):
        for key in (ValueError(), str, (ValueError, 42)):
            with self.subTest(key=key), self.assertRaises(TypeError):
                eg.catch({key: self.fail})

    def test_catch_rejects_group_types_as_keys(self):
        keys = (eg.BaseExceptionGroup, eg.ExceptionGroup, (OSError, eg.ExceptionGroup))
        for key in keys:
            with self.subTest(key=key), self.assertRaisesRegex(TypeError, "Use except"):
                eg.catch({key: self.fail})

    def test_catch_rejects_coroutine_result(self):
        async def process():
            pass

        result = process()
        self.addCleanup(result.close)
        original = ValueError("数量无效")
        with self.assertRaisesRegex(TypeError, "sync function") as caught:
            with eg.catch({ValueError: lambda group: result}):
                raise original
        self.assertIs(caught.exception.__cause__, original)

    def test_handler_failure_propagates_without_extra_group(self):
        failure = RuntimeError("处理失败")

        def handler(group):
            raise failure

        with self.assertRaises(RuntimeError) as caught:
            with eg.catch({ValueError: handler}):
                raise ValueError("数量无效")
        self.assertIs(caught.exception, failure)

    def test_handler_failure_preserves_unmatched_errors(self):
        failure = RuntimeError("处理失败")
        missing = FileNotFoundError("附件缺失")

        def handler(group):
            raise failure

        with self.assertRaises(eg.ExceptionGroup) as caught:
            with eg.catch({ValueError: handler}):
                raise eg.ExceptionGroup("导入失败", [ValueError(), missing])

        new_error, rest = caught.exception.exceptions
        self.assertIs(new_error, failure)
        self.assertEqual(rest.message, "导入失败")
        self.assertEqual(rest.exceptions, (missing,))

    def test_suppress_rejects_instance_instead_of_type(self):
        with self.assertRaises(TypeError):
            with eg.suppress(ValueError()):
                raise ValueError("数量无效")


class HandlerTests(unittest.TestCase):
    def test_catch_dispatches_one_group_per_handler(self):
        inputs, files = [], []
        handlers = {(ValueError, TypeError): inputs.append, OSError: files.append}
        first, second, third = ValueError(), FileNotFoundError(), TypeError()
        with eg.catch(handlers):
            raise eg.ExceptionGroup("导入失败", [first, second, third])

        self.assertEqual([group.exceptions for group in inputs], [(first, third)])
        self.assertEqual([group.exceptions for group in files], [(second,)])

    def test_catch_wraps_single_exception(self):
        handled = []
        error = ValueError("数量无效")
        with eg.catch({ValueError: handled.append}):
            raise error

        self.assertEqual(len(handled), 1)
        self.assertIsInstance(handled[0], eg.ExceptionGroup)
        self.assertEqual(handled[0].exceptions, (error,))

    def test_catch_propagates_unmatched_errors(self):
        handled = []
        invalid, missing = ValueError(), FileNotFoundError()
        with self.assertRaises(eg.ExceptionGroup) as caught:
            with eg.catch({ValueError: handled.append}):
                raise eg.ExceptionGroup("导入失败", [invalid, missing])

        self.assertEqual(handled[0].exceptions, (invalid,))
        self.assertEqual(caught.exception.exceptions, (missing,))

    def test_suppress_removes_only_matching_members(self):
        remaining = OSError()
        with self.assertRaises(eg.ExceptionGroup) as caught:
            with eg.suppress(ValueError):
                raise eg.ExceptionGroup("导入失败", [ValueError(), remaining])

        self.assertEqual(caught.exception.exceptions, (remaining,))

    def test_suppress_handles_entire_group(self):
        with eg.suppress(ValueError, TypeError):
            raise eg.ExceptionGroup("校验失败", [ValueError(), TypeError()])


class FormattingTests(unittest.TestCase):
    def setUp(self):
        self.group = eg.ExceptionGroup("导入失败", [ValueError("数量无效")])

    def test_format_exception_includes_member(self):
        text = "".join(eg.format_exception(self.group))
        self.assertIn("ExceptionGroup: 导入失败", text)
        self.assertIn("ValueError: 数量无效", text)

    def test_format_exception_only_shows_summary(self):
        text = "".join(eg.format_exception_only(self.group))
        self.assertIn("ExceptionGroup: 导入失败", text)
        self.assertNotIn("ValueError: 数量无效", text)

    def test_print_exception_writes_to_stream(self):
        output = StringIO()
        eg.print_exception(self.group, file=output)
        self.assertEqual(output.getvalue(), "".join(eg.format_exception(self.group)))

    def test_print_exc_uses_active_exception(self):
        output = StringIO()
        try:
            raise self.group
        except eg.ExceptionGroup:
            eg.print_exc(file=output)

        self.assertIn("Exception Group Traceback", output.getvalue())
        self.assertIn("ValueError: 数量无效", output.getvalue())


class Ex05ComposeTests(unittest.TestCase):
    def test_read_positive_quantity(self):
        self.assertEqual(ex05.read_quantity('{"quantity": 12}'), 12)

    def test_malformed_json_keeps_specific_error_type(self):
        with self.assertRaises(json.JSONDecodeError):
            ex05.read_quantity('{"quantity": }')

    def test_missing_quantity_or_non_object(self):
        for text in ("{}", "[]", "null"):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, "缺少 quantity"):
                    ex05.read_quantity(text)

    def test_quantity_must_be_a_positive_integer(self):
        for value in (0, -1, 1.5, "5", True, None):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "正整数"):
                ex05.read_quantity(json.dumps({"quantity": value}))

    def test_mixed_batch_preserves_record_numbers_and_totals(self):
        with redirect_stdout(StringIO()) as output:
            ex05.main()

        lines = output.getvalue().splitlines()
        self.assertEqual(lines[0], "JSON 语法错误（1 条）")
        self.assertTrue(lines[1].startswith("- 第 3 条："))
        self.assertEqual(
            lines[2:],
            [
                "数量校验错误（2 条）",
                "- 第 2 条：数量必须是正整数，收到 -2",
                "- 第 4 条：数量必须是正整数，收到 '5'",
                "有效记录 2 条，合计入库 20 件。",
            ],
        )

    def test_valid_batch_only_prints_total(self):
        records = ('{"quantity": 1}', '{"quantity": 6}')
        output = StringIO()
        with patch.object(ex05, "RECORDS", records), redirect_stdout(output):
            ex05.main()
        self.assertEqual(output.getvalue().strip(), "有效记录 2 条，合计入库 7 件。")


class Ex06OptionsTests(unittest.TestCase):
    def test_parse_integer(self):
        self.assertEqual(ex06.parse_quantity("42"), 42)

    def test_parse_failure_preserves_original_cause(self):
        with self.assertRaisesRegex(ValueError, "第 2 行数量必须是整数") as caught:
            ex06.parse_quantity("abc")
        self.assertIsInstance(caught.exception.__cause__, ValueError)
        self.assertIn("abc", str(caught.exception.__cause__))

    def test_traceback_limits_and_chains(self):
        with redirect_stdout(StringIO()) as output:
            ex06.main()

        # 按选项拆分实际输出，只检查回溯帧和异常内容，不依赖源码行号。
        sections = output.getvalue().split("limit=")[1:]
        expected = [
            ("0, chain=True", 0, True),
            ("-1, chain=True", 2, True),
            ("-1, chain=False", 1, False),
        ]
        self.assertEqual(len(sections), len(expected))
        for section, (label, frames, show_cause) in zip(sections, expected):
            with self.subTest(options=label):
                header, text = section.split("\n", 1)
                self.assertEqual(header, label)
                self.assertEqual(text.count('File "ex06_options.py"'), frames)
                self.assertEqual(text.count("in parse_quantity"), frames)
                self.assertEqual("invalid literal" in text, show_cause)
                self.assertIn("ValueError: 第 2 行数量必须是整数", text)
                self.assertIn("KeyError: 'sku'", text)


class Ex07UnicodeTests(unittest.TestCase):
    def test_matches_a01(self):
        cases = [
            (ValueError("A01：缺少单位"), True),
            (ValueError("Ａ０１：缺少单位"), True),
            (ValueError("Ａ0１：数量无效"), True),
            (ValueError("Ｂ０２：缺少名称"), False),
            (ValueError("A010：编码过长"), False),
            (ValueError("：没有编码"), False),
            (ValueError("B02：应改为 A01"), False),
            (TypeError("A01：类型错误"), False),
        ]
        for error, expected in cases:
            with self.subTest(error=error):
                self.assertIs(ex07.matches_a01(error), expected)

    def test_split_preserves_members_and_order(self):
        full = ValueError("Ａ０１：数量无效")
        half = ValueError("A01：缺少单位")
        other = ValueError("Ｂ０２：缺少名称")
        cases = [
            ("全部匹配", (full, half), (full, half), None),
            ("部分匹配", (full, other, half), (full, half), (other,)),
            ("没有匹配", (other,), None, (other,)),
        ]
        for label, members, expected_match, expected_rest in cases:
            with self.subTest(case=label):
                group = eg.ExceptionGroup("入库校验失败", members)
                matched, rest = group.split(ex07.matches_a01)
                self.assertEqual(
                    matched.exceptions if matched is not None else None, expected_match
                )
                self.assertEqual(
                    rest.exceptions if rest is not None else None, expected_rest
                )

    def test_output_keeps_original_codes_and_separate_notes(self):
        with redirect_stdout(StringIO()) as output:
            ex07.main()

        matched, rest = output.getvalue().split("其他商品\n")
        cases = [
            ("匹配", matched, ["Ａ０１：数量必须大于零", "A01：缺少单位"], True),
            ("剩余", rest, ["Ｂ０２：缺少商品名称"], False),
        ]
        for label, text, messages, has_note in cases:
            with self.subTest(group=label):
                self.assertIn("入库校验失败", text)
                self.assertIn("📦 批次：春季入库", text)
                self.assertEqual("🔎 请核对商品 A01" in text, has_note)
                self.assertEqual(text.count("ValueError:"), len(messages))
                for message in messages:
                    self.assertIn(f"ValueError: {message}", text)


if __name__ == "__main__":
    unittest.main()

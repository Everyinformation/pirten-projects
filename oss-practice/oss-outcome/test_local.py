"""从项目根目录运行 python3 -B -m unittest -v test_local。"""

import math
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from examples_local import ex05_compose, ex06_options, ex07_unicode


SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
try:
    import outcome
finally:
    sys.path.pop(0)

if Path(outcome.__file__).resolve() != SRC / "outcome" / "__init__.py":
    raise ImportError("测试必须使用当前项目的 src/outcome")


class OutcomeTests(unittest.TestCase):
    def test_capture_forwards_arguments(self):
        result = outcome.capture(int, "2A", base=16)
        self.assertIsInstance(result, outcome.Outcome)
        self.assertIsInstance(result, outcome.Value)
        self.assertEqual(result.value, 42)
        self.assertEqual(result.unwrap(), 42)

    def test_capture_preserves_exception(self):
        result = outcome.capture(int, "abc")
        self.assertIsInstance(result, outcome.Outcome)
        self.assertIsInstance(result, outcome.Error)
        self.assertIsInstance(result.error, ValueError)
        with self.assertRaises(ValueError) as caught:
            result.unwrap()
        self.assertIs(caught.exception, result.error)

    def test_returned_exception_is_a_value(self):
        exc = ValueError("作为返回值")
        result = outcome.capture(lambda: exc)
        self.assertIsInstance(result, outcome.Value)
        self.assertIs(result.unwrap(), exc)

    def test_error_requires_exception_instance(self):
        for invalid in ("无效输入", None, ValueError):
            with self.subTest(invalid=invalid):
                with self.assertRaises(TypeError):
                    outcome.Error(invalid)

    def test_value_unwrap_only_once(self):
        result = outcome.Value(None)
        self.assertIsNone(result.unwrap())
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()

    def test_failed_unwrap_also_consumes_result(self):
        result = outcome.Error(ValueError("无效输入"))
        with self.assertRaises(ValueError):
            result.unwrap()
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()


class CaptureEdgeTests(unittest.TestCase):
    def test_empty_and_falsy_values_are_preserved(self):
        for value in (None, False, 0, "", b"", [], {}):
            with self.subTest(value=value):
                result = outcome.capture(lambda x: x, value)
                self.assertIsInstance(result, outcome.Value)
                self.assertIs(result.unwrap(), value)

    def test_invalid_integer_inputs(self):
        for value, error_type in (("", ValueError), (None, TypeError)):
            with self.subTest(value=value):
                result = outcome.capture(int, value)
                self.assertIsInstance(result, outcome.Error)
                with self.assertRaises(error_type):
                    result.unwrap()

    def test_large_integers_keep_precision(self):
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                result = outcome.capture(pow, sign * 2, 4097)
                self.assertEqual(result.unwrap(), sign * (1 << 4097))

    def test_nonfinite_floats_are_values(self):
        for text in ("inf", "-inf", "nan"):
            with self.subTest(text=text):
                result = outcome.capture(float, text)
                self.assertIsInstance(result, outcome.Value)
                value = result.unwrap()
                if text == "nan":
                    self.assertTrue(math.isnan(value))
                else:
                    self.assertEqual(value, math.inf if text == "inf" else -math.inf)

    def test_empty_iterator_raises_stop_iteration(self):
        result = outcome.capture(next, iter(()))
        self.assertIsInstance(result, outcome.Error)
        with self.assertRaises(StopIteration):
            result.unwrap()


class CaptureErrorTests(unittest.TestCase):
    def test_missing_function_raises_directly(self):
        # 缺少 capture 自身的必需参数，调用还没进入捕获逻辑。
        with self.assertRaises(TypeError):
            outcome.capture()

    def test_non_callable_returns_error(self):
        result = outcome.capture(None)
        self.assertIsInstance(result, outcome.Error)
        self.assertIsInstance(result.error, TypeError)
        with self.assertRaises(TypeError) as caught:
            result.unwrap()
        self.assertIs(caught.exception, result.error)

    def test_invalid_forwarded_arguments_return_error(self):
        def double(number):
            return number * 2

        for args, kwargs in [((), {}), ((1, 2), {}), ((1,), {"extra": 2})]:
            with self.subTest(args=args, kwargs=kwargs):
                result = outcome.capture(double, *args, **kwargs)
                self.assertIsInstance(result, outcome.Error)
                with self.assertRaises(TypeError):
                    result.unwrap()


def receiver():
    try:
        value = yield
    except ValueError as exc:
        yield exc
    else:
        yield value * 2


class SendTests(unittest.TestCase):
    def setUp(self):
        self.gen = receiver()
        self.addCleanup(self.gen.close)
        next(self.gen)

    def test_send_value(self):
        result = outcome.Value(21)
        self.assertEqual(result.send(self.gen), 42)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()

    def test_send_throws_exception(self):
        exc = ValueError("无效输入")
        self.assertIs(outcome.Error(exc).send(self.gen), exc)

    def test_send_propagates_unhandled_exception(self):
        exc = KeyError("未知字段")
        result = outcome.Error(exc)
        with self.assertRaises(KeyError) as caught:
            result.send(self.gen)
        self.assertIs(caught.exception, exc)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()

    def test_send_rejects_non_generator(self):
        for result in (outcome.Value(1), outcome.Error(ValueError())):
            with self.subTest(result=result):
                with self.assertRaises(AttributeError):
                    result.send(object())

    def test_send_to_closed_generator_consumes_result(self):
        self.gen.close()
        result = outcome.Value(None)
        with self.assertRaises(StopIteration):
            result.send(self.gen)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()


async def parse_number(text, *, base):
    return int(text, base)


async def async_receiver():
    try:
        value = yield
    except ValueError as exc:
        yield exc
    else:
        yield value * 2


class AsyncOutcomeTests(unittest.IsolatedAsyncioTestCase):
    async def test_acapture_missing_keyword_only_argument(self):
        result = await outcome.acapture(parse_number, "2A")
        self.assertIsInstance(result, outcome.Error)
        with self.assertRaises(TypeError):
            result.unwrap()

    async def test_acapture_non_awaitable_return(self):
        # int 调用成功，但返回的整数不能被 await。
        result = await outcome.acapture(int, "42")
        self.assertIsInstance(result, outcome.Error)
        self.assertIsInstance(result.error, TypeError)
        with self.assertRaises(TypeError) as caught:
            result.unwrap()
        self.assertIs(caught.exception, result.error)

    async def test_acapture_no_arguments_returns_none(self):
        async def no_result():
            return None

        result = await outcome.acapture(no_result)
        self.assertIsInstance(result, outcome.Value)
        self.assertIsNone(result.unwrap())

    async def test_acapture_forwards_arguments(self):
        result = await outcome.acapture(parse_number, "2A", base=16)
        self.assertIsInstance(result, outcome.Value)
        self.assertEqual(result.unwrap(), 42)

    async def test_acapture_preserves_exception(self):
        result = await outcome.acapture(parse_number, "2A", base=10)
        self.assertIsInstance(result, outcome.Error)
        with self.assertRaises(ValueError) as caught:
            result.unwrap()
        self.assertIs(caught.exception, result.error)


class AsyncSendTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.gen = async_receiver()
        await self.gen.asend(None)

    async def asyncTearDown(self):
        await self.gen.aclose()

    async def test_asend_value(self):
        result = outcome.Value(21)
        self.assertEqual(await result.asend(self.gen), 42)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()

    async def test_asend_throws_exception(self):
        exc = ValueError("无效输入")
        self.assertIs(await outcome.Error(exc).asend(self.gen), exc)

    async def test_asend_propagates_unhandled_exception(self):
        exc = KeyError("未知字段")
        result = outcome.Error(exc)
        with self.assertRaises(KeyError) as caught:
            await result.asend(self.gen)
        self.assertIs(caught.exception, exc)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()

    async def test_asend_rejects_non_generator(self):
        for result in (outcome.Value(1), outcome.Error(ValueError())):
            with self.subTest(result=result):
                with self.assertRaises(AttributeError):
                    await result.asend(object())

    async def test_asend_to_closed_generator_consumes_result(self):
        await self.gen.aclose()
        result = outcome.Value(None)
        with self.assertRaises(StopAsyncIteration):
            await result.asend(self.gen)
        with self.assertRaises(outcome.AlreadyUsedError):
            result.unwrap()


def run_example(main):
    """收集示例输出，并隔离 main() 对模块搜索路径的修改。"""
    output = StringIO()
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
        main()
    return output.getvalue().splitlines()


class Ex05ComposeTests(unittest.TestCase):
    def test_skips_bad_records_and_counts_later_events(self):
        lines = run_example(ex05_compose.main)
        self.assertEqual(lines[0], "跳过第 2 行：JSON 语法错误（第 11 列）")
        self.assertEqual(lines[1], "跳过第 4 行：缺少有效的 event 字段")
        self.assertEqual(
            lines[2:], ["有效事件共 4 条", "  retry: 2", "  start: 1", "  finish: 1"]
        )

    def test_trims_event_names_before_counting(self):
        logs = ['{"event": " done "}', '{"event": "done"}']
        with patch.object(ex05_compose, "LOG_LINES", logs):
            lines = run_example(ex05_compose.main)
        self.assertEqual(lines, ["有效事件共 2 条", "  done: 2"])

    def test_rejects_non_objects_and_invalid_event_fields(self):
        for record in ("[]", '{"event": null}', '{"event": 1}', '{"event": " "}'):
            with self.subTest(record=record):
                with patch.object(ex05_compose, "LOG_LINES", [record]):
                    lines = run_example(ex05_compose.main)
                self.assertEqual(
                    lines, ["跳过第 1 行：缺少有效的 event 字段", "有效事件共 0 条"]
                )

    def test_unexpected_decoder_error_propagates(self):
        with patch.object(ex05_compose, "LOG_LINES", [None]):
            with self.assertRaises(TypeError):
                run_example(ex05_compose.main)


class Ex06OptionsTests(unittest.TestCase):
    def send_to_receiver(self, result):
        gen = ex06_options.describe_result()
        self.addCleanup(gen.close)
        next(gen)
        return result.send(gen=gen)

    def test_length_key_and_optional_default(self):
        lines = run_example(ex06_options.main)
        self.assertEqual(
            [line.partition(" -> ")[2] for line in lines],
            [
                "Value -> 选中 'apple'",
                "Value -> 选中 '备用词'",
                "Error -> 没有候选词，也没有提供默认值",
            ],
        )

    def test_receiver_accepts_empty_word_as_value(self):
        self.assertEqual(self.send_to_receiver(outcome.Value("")), "选中 ''")

    def test_receiver_handles_value_error(self):
        message = self.send_to_receiver(outcome.Error(ValueError()))
        self.assertEqual(message, "没有候选词，也没有提供默认值")

    def test_receiver_propagates_other_exceptions(self):
        exc = TypeError("候选词类型错误")
        with self.assertRaises(TypeError) as caught:
            self.send_to_receiver(outcome.Error(exc))
        self.assertIs(caught.exception, exc)


class Ex07UnicodeTests(unittest.TestCase):
    def test_encoding_round_trips(self):
        cases = [
            ("", "utf-8", 0),
            ("你好，世界", "gbk", 10),
            ("你好，世界🌏", "utf-8", 19),
            ("你好，世界🌏", "gb18030", 14),
            ("e\u0301", "utf-8", 3),  # e 和组合重音符应保留为两个码点。
        ]
        for text, encoding, byte_count in cases:
            with self.subTest(text=text, encoding=encoding):
                encoded = outcome.capture(text.encode, encoding)
                self.assertIsInstance(encoded, outcome.Value)
                data = encoded.unwrap()
                self.assertEqual(len(data), byte_count)
                decoded = outcome.capture(data.decode, encoding)
                self.assertIsInstance(decoded, outcome.Value)
                self.assertEqual(decoded.unwrap(), text)

    def test_encoding_error_preserves_character_range(self):
        cases = [
            ("你好，世界🌏", "gbk", 5, "🌏"),
            ("A中文B", "ascii", 1, "中文"),
            ("雪花", "latin-1", 0, "雪花"),
        ]
        for text, encoding, start, invalid in cases:
            with self.subTest(text=text, encoding=encoding):
                result = outcome.capture(text.encode, encoding)
                self.assertIsInstance(result, outcome.Error)
                with self.assertRaises(UnicodeEncodeError) as caught:
                    result.unwrap()
                exc = caught.exception
                self.assertIs(exc, result.error)
                self.assertEqual(exc.start, start)
                self.assertEqual(exc.object[exc.start:exc.end], invalid)

    def test_example_continues_after_encoding_error(self):
        lines = run_example(ex07_unicode.main)
        expected = [
            ("utf-8", "Value：19 字节，解码得到 你好，世界🌏"),
            ("gbk", "Error：UnicodeEncodeError，索引 5 处的 '🌏' 无法编码"),
            ("gb18030", "Value：14 字节，解码得到 你好，世界🌏"),
        ]
        self.assertEqual(lines[0], "原文：你好，世界🌏（6 个 Unicode 码点）")
        self.assertEqual(len(lines), len(expected) + 1)
        for index, (encoding, message) in enumerate(expected, start=1):
            with self.subTest(encoding=encoding):
                self.assertEqual(lines[index], f"{encoding} -> {message}")


if __name__ == "__main__":
    unittest.main()

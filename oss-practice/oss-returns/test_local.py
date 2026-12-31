"""本地核心 API 测试。在项目根目录运行 python3 -B -m unittest -v test_local。"""

import math
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from datetime import date
from decimal import Decimal
from io import StringIO
from json import JSONDecodeError
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

import returns
from returns.context import Reader, ReaderResult
from returns.converters import flatten, maybe_to_result, result_to_maybe
from returns.curry import curry, partial
from returns.future import Future, future_safe
from returns.io import IO, IOFailure, IOResult, IOSuccess, impure, impure_safe
from returns.iterables import Fold
from returns.maybe import Maybe, Nothing, Some, maybe
from returns.methods import partition
from returns.pipeline import flow, is_successful, managed, pipe
from returns.pointfree import alt, bind, map_
from returns.primitives.exceptions import UnwrapFailedError
from returns.result import Failure, Result, Success, attempt, safe

# 示例会调整模块搜索路径，导入后恢复原路径。
with patch.object(sys, 'path', sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


def setUpModule() -> None:
    if Path(returns.__file__).resolve() != ROOT / 'returns' / '__init__.py':
        raise ImportError('测试需要使用当前项目的 returns 包')


@safe(exceptions=(ValueError,))
def parse_int(text: str) -> int:
    return int(text)


def positive(value: int) -> Result[int, str]:
    return Success(value) if value > 0 else Failure('必须为正数')


class ResultTests(unittest.TestCase):
    def test_map_wraps_while_bind_reuses_result(self):
        self.assertEqual(Success(2).map(positive), Success(Success(2)))
        self.assertEqual(Success(2).bind(positive), Success(2))
        self.assertEqual(Success(0).bind(positive), Failure('必须为正数'))

    def test_failure_skips_success_callbacks(self):
        failed = Failure('无效输入')
        self.assertEqual(failed.map(self.fail).bind(self.fail), failed)
        self.assertEqual(failed.value_or(10), 10)

    def test_alt_changes_error_and_lash_recovers(self):
        failed = Failure('empty').alt(str.upper)
        self.assertEqual(failed.failure(), 'EMPTY')
        recovered = failed.lash(lambda error: Success(len(error)))
        self.assertEqual(recovered, Success(5))
        self.assertEqual(Success(0).alt(self.fail).lash(self.fail), Success(0))

    def test_apply_uses_wrapped_function(self):
        self.assertEqual(Success(-3).apply(Success(abs)), Success(3))
        self.assertEqual(Success(-3).apply(Failure('缺少函数')), Failure('缺少函数'))

    def test_unwrap_failure_preserves_the_exception(self):
        failed = parse_int('abc')
        with self.assertRaises(UnwrapFailedError) as caught:
            failed.unwrap()
        self.assertIs(caught.exception.halted_container, failed)
        self.assertIs(caught.exception.__cause__, failed.failure())
        self.assertIsInstance(failed.failure(), ValueError)

    def test_safe_only_catches_selected_exceptions(self):
        @safe(exceptions=(ValueError,))
        def reciprocal(text: str) -> float:
            return 1 / int(text)

        self.assertEqual(reciprocal('4').unwrap(), 0.25)
        self.assertIsInstance(reciprocal('abc').failure(), ValueError)
        with self.assertRaises(ZeroDivisionError):
            reciprocal('0')

    def test_attempt_keeps_the_input_on_failure(self):
        parse = attempt(int)
        self.assertEqual(parse('42'), Success(42))
        self.assertEqual(parse('2#'), Failure('2#'))

    def test_do_stops_at_first_failure(self):
        result = Result.do(
            x + y for x in Failure('先失败') for y in Failure('后失败')
        )
        self.assertEqual(result, Failure('先失败'))

    def test_safe_handles_empty_and_malformed_text(self):
        for text in ('', ' \t\n', '2#', '\x00'):
            with self.subTest(text=text):
                failed = parse_int(text).map(self.fail)
                self.assertIsInstance(failed.failure(), ValueError)
        self.assertEqual(parse_int(' ４ '), Success(4))

    def test_large_signed_integers_keep_exact_precision(self):
        large = 2**256 + 1
        for number, expected in (
            (large, Success(large)),
            (-large, Failure('必须为正数')),
        ):
            with self.subTest(number=number):
                parsed = parse_int(str(number))
                self.assertEqual(parsed.map(abs), Success(large))
                self.assertEqual(parsed.bind(positive), expected)

    def test_none_can_be_a_value_or_an_error(self):
        self.assertIsNone(Success(None).value_or('默认值'))
        self.assertEqual(Failure(None).value_or('默认值'), '默认值')
        self.assertIsNone(Failure(None).failure())
        with self.assertRaises(UnwrapFailedError):
            Success(None).failure()

    def test_apply_keeps_first_error_even_when_empty(self):
        self.assertEqual(Failure('').apply(Failure('后失败')), Failure(''))

    def test_default_safe_wraps_invalid_argument_types(self):
        parse = safe(int)
        for invalid in (None, [], {}):
            with self.subTest(invalid=invalid):
                result = parse(invalid)
                self.assertIsInstance(result, Failure)
                self.assertIsInstance(result.failure(), TypeError)

    def test_map_propagates_parse_error_but_safe_bind_returns_failure(self):
        text = Success('3.5')
        with self.assertRaises(ValueError):
            text.map(int)
        failed = text.bind(parse_int)
        self.assertIsInstance(failed.failure(), ValueError)

    def test_unwrap_business_error_has_no_exception_cause(self):
        failed = positive(-1)
        with self.assertRaises(UnwrapFailedError) as caught:
            failed.unwrap()
        self.assertIs(caught.exception.halted_container, failed)
        self.assertIsNone(caught.exception.__cause__)


class MaybeTests(unittest.TestCase):
    def test_optional_none_and_explicit_none_differ(self):
        self.assertIs(Maybe.from_optional(None), Nothing)
        self.assertEqual(Maybe.from_value(None), Some(None))
        self.assertIsNone(Some(None).value_or('默认值'))

    def test_falsey_values_are_present(self):
        for value in (0, '', False):
            with self.subTest(value=value):
                self.assertIs(Maybe.from_optional(value).value_or(1), value)

    def test_maybe_decorator_and_bind_optional(self):
        @maybe
        def lookup(key: str) -> str | None:
            return {'A': 'PEN'}.get(key)

        prices = {'PEN': 5}
        self.assertEqual(lookup('A').bind_optional(prices.get), Some(5))
        self.assertIs(lookup('B').bind_optional(self.fail), Nothing)
        self.assertIs(Some('BOX').bind_optional(prices.get), Nothing)

    def test_lazy_default_only_runs_for_nothing(self):
        self.assertEqual(Some(0).or_else_call(self.fail), 0)
        self.assertEqual(Nothing.or_else_call(lambda: 7), 7)

    def test_nothing_cannot_be_unwrapped(self):
        with self.assertRaises(UnwrapFailedError):
            Nothing.unwrap()

    def test_empty_collections_are_present(self):
        for value in ([], {}, (), set(), b''):
            with self.subTest(value=value):
                wrapped = Maybe.from_optional(value)
                self.assertTrue(wrapped)
                self.assertEqual(wrapped.map(len), Some(0))

    def test_map_and_bind_optional_treat_none_differently(self):
        lookup = {}.get
        self.assertEqual(Some('缺失').map(lookup), Some(None))
        missing = Some('缺失').bind_optional(lookup)
        self.assertIs(missing, Nothing)
        self.assertIs(missing.map(self.fail).bind(self.fail), Nothing)

    def test_nonfinite_floats_remain_present(self):
        # NaN 与自身也不相等，用 isnan 检查解包结果。
        self.assertTrue(math.isnan(Maybe.from_optional(math.nan).unwrap()))
        for value in (math.inf, -math.inf):
            with self.subTest(value=value):
                self.assertEqual(Maybe.from_optional(value).value_or(0), value)

    def test_maybe_propagates_invalid_input_instead_of_returning_nothing(self):
        @maybe
        def optional_count(text: str) -> int | None:
            return int(text) if text else None

        self.assertIs(optional_count(''), Nothing)
        with self.assertRaises(ValueError):
            optional_count('两件')

    def test_some_rejects_failure_extraction(self):
        present = Some(0)
        with self.assertRaises(UnwrapFailedError) as caught:
            present.failure()
        self.assertIs(caught.exception.halted_container, present)


class IOTests(unittest.TestCase):
    def test_impure_runs_immediately_and_wraps_the_value(self):
        events = []

        @impure
        def record(event: str) -> int:
            events.append(event)
            return len(events)

        count = record('提交')
        self.assertEqual(events, ['提交'])
        self.assertEqual(count.map(str).bind(lambda s: IO(s + '次')), IO('1次'))

    def test_ioresult_bind_result_preserves_io(self):
        self.assertEqual(IOSuccess(3).bind_result(positive), IOSuccess(3))
        rejected = IOSuccess(0).bind_result(positive)
        self.assertEqual(rejected, IOFailure('必须为正数'))
        failed = IOFailure('缺货')
        self.assertEqual(failed.bind_result(self.fail), failed)

    def test_ioresult_extraction_keeps_io_wrapper(self):
        self.assertEqual(IOResult.from_result(Success(2)).unwrap(), IO(2))
        self.assertEqual(IOFailure('缺货').failure(), IO('缺货'))
        self.assertEqual(IOFailure('缺货').value_or(0), IO(0))

    def test_impure_safe_converts_exception_to_iofailure(self):
        read = impure_safe({'PEN': 5}.__getitem__)
        self.assertEqual(read('PEN'), IOSuccess(5))
        self.assertEqual(read('BOX').alt(type), IOFailure(KeyError))

    def test_ioresult_preserves_none_on_either_branch(self):
        success = IOResult.from_result(Success(None))
        failure = IOResult.from_result(Failure(None))
        self.assertEqual(success.value_or(1), IO(None))
        self.assertEqual(failure.value_or(1), IO(1))
        self.assertEqual(failure.failure(), IO(None))

    def test_impure_safe_distinguishes_bad_price_from_missing_sku(self):
        prices = {'PEN': '无效单价'}

        @impure_safe(exceptions=(ValueError,))
        def read_price(sku: str) -> int:
            return int(prices[sku])

        self.assertEqual(read_price('PEN').alt(type), IOFailure(ValueError))
        with self.assertRaises(KeyError) as caught:
            read_price('BOX')
        self.assertEqual(caught.exception.args, ('BOX',))

    def test_ioresult_rejects_wrong_branch_extraction(self):
        error = ValueError('无效数量')
        with self.assertRaises(UnwrapFailedError) as caught:
            IOFailure(error).unwrap()
        self.assertIs(caught.exception.__cause__, error)
        with self.assertRaises(UnwrapFailedError):
            IOSuccess(1).failure()


class CompositionTests(unittest.TestCase):
    def test_result_and_maybe_conversions(self):
        self.assertEqual(result_to_maybe(Success(None)), Some(None))
        self.assertIs(result_to_maybe(Failure('缺值')), Nothing)
        self.assertEqual(maybe_to_result(Nothing, '缺值'), Failure('缺值'))
        self.assertEqual(maybe_to_result(Some(0)), Success(0))

    def test_flatten_removes_one_container_layer(self):
        self.assertEqual(flatten(Success(Failure('错误'))), Failure('错误'))
        self.assertEqual(flatten(Some(Some(2))), Some(2))

    def test_flow_and_pipe_preserve_each_failure_reason(self):
        steps = (
            parse_int,
            alt(lambda _: '格式错误'),
            bind(positive),
            map_(lambda n: n * 10),
        )
        subtotal = pipe(*steps)
        for text, expected in (
            ('3', Success(30)),
            ('0', Failure('必须为正数')),
            ('abc', Failure('格式错误')),
        ):
            with self.subTest(text=text):
                self.assertEqual(flow(text, *steps), expected)
                self.assertEqual(subtotal(text), expected)

    def test_partial_binds_keyword_arguments(self):
        parse_hex = partial(int, base=16)
        self.assertEqual(parse_hex('10'), 16)
        self.assertEqual(parse_hex('FF'), 255)

    def test_partition_preserves_order_within_each_group(self):
        rows = [Failure('B'), Success(3), Failure('A'), Success(1)]
        self.assertEqual(partition(rows), ([3, 1], ['B', 'A']))
        self.assertEqual(partition([]), ([], []))

    def test_is_successful_checks_branch_not_truthiness(self):
        self.assertTrue(is_successful(Success(False)))
        self.assertTrue(is_successful(Some(0)))
        self.assertFalse(is_successful(Nothing))
        self.assertFalse(is_successful(IOFailure('错误')))

    def test_maybe_conversion_distinguishes_none_from_missing(self):
        self.assertEqual(maybe_to_result(Some(None)), Success(None))
        self.assertEqual(maybe_to_result(Nothing), Failure(None))
        self.assertIs(result_to_maybe(Failure(None)), Nothing)

    def test_empty_iterator_keeps_fold_initial_value(self):
        seed = Success((7,))
        self.assertEqual(Fold.collect(iter(()), seed), seed)
        self.assertEqual(Fold.collect_all(iter(()), seed), seed)

    def test_fold_with_only_failures(self):
        failures = [Failure('第一条'), Failure('第二条')]
        self.assertEqual(Fold.collect(failures, Success(())), Failure('第一条'))
        self.assertEqual(Fold.collect_all(failures, Success(())), Success(()))

    def test_curry_rejects_duplicate_and_unknown_keywords(self):
        @curry
        def subtotal(count: int, *, price: int) -> int:
            return count * price

        priced = subtotal(price=10)
        with self.assertRaises(TypeError):
            priced(2, price=5)
        with self.assertRaises(TypeError):
            priced(2, discount=1)
        self.assertEqual(priced(2), 20)

    def test_managed_skips_use_and_release_if_acquisition_fails(self):
        use, release = Mock(), Mock()
        failed = IOFailure('资源不可用')
        self.assertEqual(managed(use, release)(failed), failed)
        use.assert_not_called()
        release.assert_not_called()

    def test_managed_releases_resource_after_invalid_input(self):
        release = Mock(return_value=IOSuccess(None))
        process = managed(
            lambda count: IOResult.from_result(positive(count)),
            release,
        )
        self.assertEqual(process(IOSuccess(-1)), IOFailure('必须为正数'))
        release.assert_called_once_with(-1, Failure('必须为正数'))


class ContextTests(unittest.TestCase):
    def test_reader_bind_shares_the_environment(self):
        quantity = Reader(lambda env: env['count'])
        total = quantity.bind(lambda n: Reader(lambda env: n * env['price']))
        self.assertEqual(total({'count': 3, 'price': 8}), 24)
        self.assertEqual(total({'count': 2, 'price': 5}), 10)

    def test_reader_result_uses_the_supplied_catalog(self):
        price = ReaderResult(
            lambda catalog: maybe_to_result(
                Maybe.from_optional(catalog.get('PEN')), '未知商品',
            ),
        )
        subtotal = price.map(lambda amount: amount * 3)
        self.assertEqual(subtotal({'PEN': 5}), Success(15))
        self.assertEqual(subtotal({}), Failure('未知商品'))

    def test_reader_result_skips_validation_on_invalid_config(self):
        limit = ReaderResult(lambda config: parse_int(config['limit']))
        checked = limit.bind_result(self.fail)
        self.assertIsInstance(checked({'limit': '?'}).failure(), ValueError)
        with self.assertRaises(KeyError):
            checked({})


class FutureTests(unittest.IsolatedAsyncioTestCase):
    async def test_await_future_returns_io(self):
        value = Future.from_value(3).map(lambda n: n + 1)
        self.assertEqual(await value, IO(4))

    async def test_future_safe_wraps_success_and_failure(self):
        @future_safe
        async def parse(text: str) -> int:
            return int(text)

        self.assertEqual(await parse('3').bind_result(positive), IOSuccess(3))
        failed = await parse('abc').map(self.fail).alt(type)
        self.assertEqual(failed, IOFailure(ValueError))

    async def test_future_can_be_awaited_twice_when_value_is_none(self):
        value = Future.from_value(None)
        self.assertEqual(await value, IO(None))
        self.assertEqual(await value, IO(None))

    async def test_future_safe_propagates_unlisted_exception_on_await(self):
        @future_safe(exceptions=(ValueError,))
        async def reciprocal(text: str) -> float:
            return 1 / int(text)

        invalid = await reciprocal('?').alt(type)
        self.assertEqual(invalid, IOFailure(ValueError))
        pending = reciprocal('0')
        with self.assertRaises(ZeroDivisionError):
            await pending


class Ex05ComposeTests(unittest.TestCase):
    def test_decode_uses_decimal_for_integer_and_fraction(self):
        data = ex05_compose.decode('{"whole":12,"part":0.10}').unwrap()
        self.assertIsInstance(data['whole'], Decimal)
        self.assertIsInstance(data['part'], Decimal)
        self.assertEqual(data['whole'], Decimal('12'))
        self.assertEqual(data['part'], Decimal('0.10'))

    def test_parse_order_translates_json_errors(self):
        for line in ('', '{"amount":}'):
            with self.subTest(line=line):
                error = ex05_compose.decode(line).failure()
                self.assertIsInstance(error, JSONDecodeError)
                self.assertEqual(
                    ex05_compose.parse_order(line), Failure('JSON 解析失败'),
                )

    def test_parse_order_checks_leap_days(self):
        valid = '{"date":"2024-02-29","amount":0.01}'
        invalid = '{"date":"2023-02-29","amount":0.01}'
        self.assertEqual(
            ex05_compose.parse_order(valid),
            Success((date(2024, 2, 29), Decimal('0.01'))),
        )
        self.assertEqual(ex05_compose.parse_order(invalid), Failure('日期无效'))

    def test_validate_requires_an_object_and_a_date_string(self):
        for row in (None, [], '订单'):
            with self.subTest(row=row):
                self.assertEqual(
                    ex05_compose.validate(row), Failure('订单应为 JSON 对象'),
                )
        for row in (
            {'amount': Decimal(1)},
            {'date': 20240301, 'amount': Decimal(1)},
        ):
            with self.subTest(row=row):
                self.assertEqual(
                    ex05_compose.validate(row), Failure('缺少日期或日期类型错误'),
                )

    def test_parse_order_rejects_missing_or_invalid_amounts(self):
        for line in (
            '{"date":"2024-03-01"}',
            '{"date":"2024-03-01","amount":null}',
            '{"date":"2024-03-01","amount":true}',
            '{"date":"2024-03-01","amount":"1.20"}',
            '{"date":"2024-03-01","amount":0}',
            '{"date":"2024-03-01","amount":-1}',
        ):
            with self.subTest(line=line):
                self.assertEqual(
                    ex05_compose.parse_order(line), Failure('金额必须是正数'),
                )

    def test_parse_order_rejects_excess_precision_without_rounding(self):
        line = '{"date":"2024-03-01","amount":1.235}'
        self.assertEqual(
            ex05_compose.parse_order(line), Failure('金额最多保留两位小数'),
        )

    def test_summarize_empty_iterator(self):
        self.assertEqual(ex05_compose.summarize(iter(())), ({}, []))

    def test_summarize_keeps_line_numbers_and_continues_after_errors(self):
        lines = iter([
            '{"date":"2024-03-01","amount":0.10}',
            '{"date":"2024-02-30","amount":5}',
            '{"date":"2024-02-29","amount":12}',
            '{',
            '{"date":"2024-03-01","amount":0.20}',
        ])
        totals, errors = ex05_compose.summarize(lines)
        self.assertEqual(totals, {
            date(2024, 3, 1): Decimal('0.30'),
            date(2024, 2, 29): Decimal('12'),
        })
        self.assertEqual(errors, ['第 2 行  日期无效', '第 4 行  JSON 解析失败'])


class Ex06OptionsTests(unittest.TestCase):
    def test_one_unit_is_in_stock(self):
        result = ex06_options.check_stock('PAD', {'PAD': 1})
        self.assertEqual(result, Success('PAD'))

    def test_unregistered_sku_has_a_custom_error(self):
        result = ex06_options.check_stock('PAD', {'PEN': 3})
        self.assertEqual(result, Failure('PAD 未登记'))

    def test_registered_nonpositive_stock_is_sold_out(self):
        for count in (0, -1):
            with self.subTest(count=count):
                result = ex06_options.check_stock('PAD', {'PAD': count})
                self.assertEqual(result, Failure('PAD 缺货'))

    def test_example_compares_fold_strategies_and_initial_items(self):
        # 三种收集方式只在示例入口执行，直接检查该次运行的结果。
        output = StringIO()
        with (
            patch.object(sys, 'path', sys.path.copy()),
            redirect_stdout(output),
        ):
            demo = runpy.run_path(ex06_options.__file__, run_name='__main__')
        self.assertIn(
            'BOX 省略 default_error → <Failure: None>', output.getvalue(),
        )
        self.assertEqual(demo['complete'], Failure('BOX 未登记'))
        self.assertEqual(demo['available'], Success(('PEN', 'RULER')))
        self.assertEqual(demo['combined'], Success(('BAG', 'PEN', 'RULER')))


if __name__ == '__main__':
    unittest.main()

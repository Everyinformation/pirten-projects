"""本地 decorator 库的基础行为测试。"""

import unittest
from inspect import signature

from decorator import contextmanager, decorate, decorator
from examples_local.ex05_cache import memoize
from examples_local.ex06_retry import retry


def forward(func, *args, **kwargs):
    return func(*args, **kwargs)


class DecoratorTests(unittest.TestCase):
    def test_basic_decoration(self):
        @decorator
        def double_result(func, *args, **kwargs):
            return 2 * func(*args, **kwargs)

        @double_result
        def add(x, *, y):
            return x + y

        self.assertEqual(add(3, y=4), 14)

    def test_stacked_decorator_order_and_result(self):
        events = []

        @decorator
        def double(func, *args, **kwargs):
            events.append("enter double")
            result = 2 * func(*args, **kwargs)
            events.append("exit double")
            return result

        @decorator
        def increment(func, *args, **kwargs):
            events.append("enter increment")
            result = func(*args, **kwargs) + 1
            events.append("exit increment")
            return result

        @double
        @increment
        def increment_then_double(x):
            events.append("body")
            return x

        @increment
        @double
        def double_then_increment(x):
            events.append("body")
            return x

        self.assertEqual(increment_then_double(3), 8)
        self.assertEqual(
            events,
            ["enter double", "enter increment", "body", "exit increment", "exit double"],
        )

        events.clear()
        self.assertEqual(double_then_increment(3), 7)
        self.assertEqual(
            events,
            ["enter increment", "enter double", "body", "exit double", "exit increment"],
        )

    def test_signature_preserved(self):
        def scale(x: int, factor=2, *, offset=0) -> int:
            return x * factor + offset

        wrapped = decorate(scale, forward)
        self.assertEqual(wrapped.__name__, scale.__name__)
        self.assertIs(wrapped.__wrapped__, scale)
        self.assertEqual(signature(wrapped, follow_wrapped=False), signature(scale))
        self.assertEqual(wrapped(3, offset=1), 7)

    def test_parameterized_decorator(self):
        @decorator
        def repeat(func, n=1, *args, **kwargs):
            return [func(*args, **kwargs) for _ in range(n)]

        @repeat(n=3)
        def take(numbers):
            return next(numbers)

        numbers = iter([1, 2, 3, 4])
        self.assertEqual(take(numbers), [1, 2, 3])
        self.assertEqual(next(numbers), 4)

    def test_varargs_and_kwargs_forwarded(self):
        def collect(*args, **kwargs):
            return args, kwargs

        wrapped = decorate(collect, forward)
        self.assertEqual(wrapped(), ((), {}))
        self.assertEqual(
            wrapped(1, "two", None, flag=False, count=0),
            ((1, "two", None), {"flag": False, "count": 0}),
        )

    def test_default_arguments(self):
        def scale(x, factor=2):
            return x * factor

        # 调用方省略 factor 时，库应在进入装饰器逻辑前补齐默认值。
        def call_scale(func, x, factor):
            return func(x, factor)

        wrapped = decorate(scale, call_scale)
        self.assertEqual(wrapped(3), 6)
        self.assertEqual(wrapped(3, 4), 12)
        self.assertEqual(wrapped(3, factor=0), 0)

    def test_keyword_only_arguments(self):
        def format_value(value, *, prefix, suffix="!"):
            return f"{prefix}{value}{suffix}"

        wrapped = decorate(format_value, forward)
        self.assertEqual(wrapped(3, prefix="A"), "A3!")
        self.assertEqual(wrapped(3, prefix="B", suffix="?"), "B3?")
        with self.assertRaises(TypeError):
            wrapped(3)
        with self.assertRaises(TypeError):
            wrapped(3, "A")

    def test_exception_propagates_unchanged(self):
        error = ValueError("原函数抛出的异常")

        def fail():
            raise error

        wrapped = decorate(fail, forward)
        with self.assertRaises(ValueError) as caught:
            wrapped()
        self.assertIs(caught.exception, error)

    def test_return_value_unchanged(self):
        payload = {"count": 0}

        def get_payload():
            return payload

        wrapped = decorate(get_payload, forward)
        result = wrapped()
        self.assertIs(result, payload)
        self.assertEqual(result, {"count": 0})

    def test_wrapped_calls_original_function(self):
        @decorator
        def negate(func, *args, **kwargs):
            return -func(*args, **kwargs)

        def square(x):
            return x * x

        wrapped = negate(square)
        self.assertIs(wrapped.__wrapped__, square)
        self.assertEqual(wrapped(3), -9)
        self.assertEqual(wrapped.__wrapped__(3), 9)


@contextmanager
def tracked_scope(events):
    events.append("enter")
    try:
        yield "ready"
    finally:
        events.append("exit")


class ContextManagerTests(unittest.TestCase):
    def test_normal_exit(self):
        events = []
        with tracked_scope(events) as state:
            self.assertEqual(state, "ready")
            events.append("body")
        self.assertEqual(events, ["enter", "body", "exit"])

    def test_exception_exit(self):
        events = []
        error = ValueError("模拟处理失败")
        with self.assertRaises(ValueError) as caught:
            with tracked_scope(events):
                events.append("body")
                raise error
        self.assertIs(caught.exception, error)
        self.assertEqual(events, ["enter", "body", "exit"])


class MemoizeTests(unittest.TestCase):
    def test_equivalent_calls_share_cache(self):
        calls = []

        @memoize
        def power(base, *, exponent=2):
            calls.append((base, exponent))
            return base ** exponent

        self.assertEqual(power(3), 9)
        self.assertEqual(power(base=3, exponent=2), 9)
        self.assertEqual(power(3, exponent=3), 27)
        self.assertEqual(power(3), 9)
        self.assertEqual(calls, [(3, 2), (3, 3)])
        self.assertEqual((power.hits, power.misses), (2, 2))

    def test_caches_are_independent(self):
        @memoize
        def double(x):
            return x * 2

        @memoize
        def triple(x):
            return x * 3

        self.assertEqual(double(2), 4)
        self.assertEqual(double(2), 4)
        self.assertEqual(triple(2), 6)
        self.assertEqual((double.hits, double.misses), (1, 1))
        self.assertEqual((triple.hits, triple.misses), (0, 1))

    def test_failure_is_not_cached_but_zero_is(self):
        attempts = iter([1, 2])

        @memoize
        def read_value():
            if next(attempts) == 1:
                raise ValueError("暂时无法读取")
            return 0

        with self.assertRaises(ValueError):
            read_value()
        self.assertEqual(read_value(), 0)
        self.assertEqual(read_value(), 0)
        self.assertEqual((read_value.hits, read_value.misses), (1, 2))


class RetryTests(unittest.TestCase):
    def test_stops_on_success(self):
        calls = []

        @retry(max_retries=3, exceptions=(TimeoutError,))
        def task(value, *, factor):
            calls.append((value, factor))
            if len(calls) < 3:
                raise TimeoutError
            return value * factor

        self.assertEqual(task(4, factor=2), 8)
        self.assertEqual(calls, [(4, 2)] * 3)

    def test_exhaustion_reraises_last_error(self):
        for limit in (0, 1, 2):
            with self.subTest(max_retries=limit):
                errors = []

                @retry(max_retries=limit)
                def fail():
                    error = TimeoutError("超时")
                    errors.append(error)
                    raise error

                with self.assertRaises(TimeoutError) as caught:
                    fail()
                self.assertEqual(len(errors), limit + 1)
                self.assertIs(caught.exception, errors[-1])

    def test_unmatched_exception_is_not_retried(self):
        calls = []
        error = ValueError("参数错误")

        @retry(max_retries=2, exceptions=(TimeoutError,))
        def fail():
            calls.append("调用")
            raise error

        with self.assertRaises(ValueError) as caught:
            fail()
        self.assertIs(caught.exception, error)
        self.assertEqual(len(calls), 1)

    def test_invalid_retry_limits(self):
        for limit in (-1, 1.5, True):
            with self.subTest(max_retries=limit):
                with self.assertRaises(ValueError):
                    retry(limit)


if __name__ == "__main__":
    unittest.main()

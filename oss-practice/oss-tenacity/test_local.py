"""在项目根目录运行 python3 -B -S -m unittest -v test_local。"""

import unittest
from unittest.mock import AsyncMock, Mock

from tenacity import (
    AsyncRetrying,
    RetryError,
    Retrying,
    retry,
    retry_if_exception_type,
    retry_if_result,
    stop_after_attempt,
    stop_before_delay,
    wait_chain,
    wait_exponential,
    wait_fixed,
)


class TestRetryDecorator(unittest.TestCase):
    def test_success_returns_immediately(self):
        @retry()
        def read_value():
            return None

        self.assertIsNone(read_value())
        self.assertEqual(read_value.statistics["attempt_number"], 1)

    def test_default_retry_preserves_arguments(self):
        attempts = []

        @retry
        def read_value(key, *, version):
            attempts.append((key, version))
            if len(attempts) < 3:
                raise RuntimeError("数据尚未就绪")
            return "已就绪"

        self.assertEqual(read_value("item", version=2), "已就绪")
        self.assertEqual(attempts, [("item", 2)] * 3)

    def test_attempt_limit_and_fixed_wait(self):
        # 用列表记录计划等待的秒数，测试无需实际休眠。
        delays = []
        read = Mock(side_effect=RuntimeError("读取失败"))

        @retry(stop=stop_after_attempt(3), wait=wait_fixed(2), sleep=delays.append)
        def read_value():
            return read()

        with self.assertRaises(RetryError) as caught:
            read_value()

        self.assertEqual(read.call_count, 3)
        self.assertEqual(delays, [2, 2])
        last = caught.exception.last_attempt
        self.assertEqual(last.attempt_number, 3)
        self.assertIsInstance(last.exception(), RuntimeError)

    def test_reraise_preserves_last_exception(self):
        final_error = RuntimeError("最后一次失败")
        read = Mock(side_effect=[RuntimeError("首次失败"), final_error])

        @retry(stop=stop_after_attempt(2), reraise=True)
        def read_value():
            return read()

        with self.assertRaises(RuntimeError) as caught:
            read_value()

        self.assertIs(caught.exception, final_error)
        self.assertEqual(read.call_count, 2)


class TestRetryConditions(unittest.TestCase):
    def test_only_selected_exception_is_retried(self):
        read = Mock(side_effect=[TimeoutError(), ValueError("参数错误")])
        fetch = Retrying(
            retry=retry_if_exception_type(TimeoutError), stop=stop_after_attempt(3)
        )

        with self.assertRaisesRegex(ValueError, "参数错误"):
            fetch(read)

        self.assertEqual(read.call_count, 2)

    def test_retry_until_result_is_ready(self):
        read = Mock(side_effect=["", "已就绪"])
        fetch = Retrying(
            retry=retry_if_result(lambda value: value == ""), stop=stop_after_attempt(3)
        )

        self.assertEqual(fetch(read), "已就绪")
        self.assertEqual(read.call_count, 2)

    def test_exhausted_result_is_available(self):
        read = Mock(return_value="")
        fetch = Retrying(
            retry=retry_if_result(lambda value: value == ""), stop=stop_after_attempt(2)
        )

        with self.assertRaises(RetryError) as caught:
            fetch(read)

        self.assertEqual(read.call_count, 2)
        self.assertEqual(caught.exception.last_attempt.result(), "")

    def test_exception_or_result_can_trigger_retry(self):
        read = Mock(side_effect=[TimeoutError(), None, 0])
        fetch = Retrying(
            retry=retry_if_exception_type(TimeoutError)
            | retry_if_result(lambda value: value is None),
            stop=stop_after_attempt(3),
        )

        self.assertEqual(fetch(read), 0)
        self.assertEqual(read.call_count, 3)


class TestRetrying(unittest.TestCase):
    def test_before_sleep_only_runs_between_attempts(self):
        events = []

        def record_wait(state):
            events.append((state.attempt_number, state.next_action.sleep))

        fetch = Retrying(
            stop=stop_after_attempt(2),
            wait=wait_fixed(0.5),
            sleep=Mock(),
            before_sleep=record_wait,
        )
        with self.assertRaises(RetryError):
            fetch(Mock(side_effect=TimeoutError))

        self.assertEqual(events, [(1, 0.5)])

    def test_retry_code_block(self):
        attempts = []
        for attempt in Retrying(stop=stop_after_attempt(3)):
            with attempt:
                attempts.append(attempt.retry_state.attempt_number)
                if len(attempts) == 1:
                    raise RuntimeError("暂时失败")

        self.assertEqual(attempts, [1, 2])


class TestRetryBoundaries(unittest.TestCase):
    def test_retry_on_none_accepts_other_falsy_values(self):
        fetch = Retrying(
            retry=retry_if_result(lambda value: value is None),
            stop=stop_after_attempt(2),
        )
        for value in ("", [], {}, 0, False):
            with self.subTest(value=value):
                read = Mock(side_effect=[None, value])
                self.assertIs(fetch(read), value)
                self.assertEqual(read.call_count, 2)

    def test_result_filter_does_not_retry_type_error(self):
        read = Mock(side_effect=TypeError("输入类型错误"))
        fetch = Retrying(
            retry=retry_if_result(lambda value: value is None),
            stop=stop_after_attempt(2),
        )
        with self.assertRaises(TypeError):
            fetch(read)
        read.assert_called_once_with()

    def test_zero_or_one_attempt_limit_still_allows_first_call(self):
        # 停止条件在首次尝试之后才检查。
        for limit in (0, 1):
            with self.subTest(limit=limit):
                sleep = Mock()
                read = Mock(side_effect=TimeoutError)
                fetch = Retrying(stop=stop_after_attempt(limit), sleep=sleep)
                with self.assertRaises(RetryError) as caught:
                    fetch(read)
                self.assertEqual(caught.exception.last_attempt.attempt_number, 1)
                read.assert_called_once_with()
                sleep.assert_not_called()

    def test_none_or_zero_wait_schedules_zero_seconds(self):
        for wait in (None, 0):
            with self.subTest(wait=wait):
                sleep = Mock()
                read = Mock(side_effect=[TimeoutError(), "已就绪"])
                fetch = Retrying(stop=stop_after_attempt(2), wait=wait, sleep=sleep)
                self.assertEqual(fetch(read), "已就绪")
                sleep.assert_called_once_with(0)

    def test_empty_wait_chain_is_invalid(self):
        with self.assertRaises(ValueError):
            wait_chain()

    def test_stop_before_delay_includes_exact_deadline(self):
        # 固定已用时间和计划等待时间，避免依赖实际时钟。
        stop = stop_before_delay(5)
        self.assertFalse(stop(Mock(seconds_since_start=2, upcoming_sleep=2.9)))
        self.assertTrue(stop(Mock(seconds_since_start=2, upcoming_sleep=3)))

    def test_exponential_wait_caps_extreme_attempt_number(self):
        wait = wait_exponential(multiplier=2, max=60)
        self.assertEqual(wait(Mock(attempt_number=1)), 2)
        self.assertEqual(wait(Mock(attempt_number=1_000_000)), 60)


class TestAsyncRetrying(unittest.IsolatedAsyncioTestCase):
    async def test_async_retry_awaits_sleep(self):
        read = AsyncMock(side_effect=[TimeoutError(), "已就绪"])
        sleep = AsyncMock()
        fetch = AsyncRetrying(
            stop=stop_after_attempt(2), wait=wait_fixed(1), sleep=sleep
        )

        self.assertEqual(await fetch(read), "已就绪")
        self.assertEqual(read.await_count, 2)
        sleep.assert_awaited_once_with(1)


if __name__ == "__main__":
    unittest.main()

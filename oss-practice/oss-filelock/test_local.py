"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import csv
import math
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import chdir, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import TIMEOUT_MAX, Barrier
from types import ModuleType
from unittest.mock import Mock, patch

# 直接测试本地源码。未构建时，仅在内存中补上构建工具生成的版本信息。
SRC = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(SRC))
if not (SRC / "filelock" / "version.py").is_file():
    version_module = ModuleType("filelock.version")
    version_module.version = "0+local"
    sys.modules.setdefault("filelock.version", version_module)

import filelock

if Path(filelock.__file__).resolve() != SRC / "filelock" / "__init__.py":
    raise ImportError("测试必须使用本项目的 src/filelock")

# 示例会自行调整导入路径，仅在导入期间使用这份路径副本。
with patch.object(sys, "path", [str(SRC.parent), *sys.path]):
    from examples_local import ex05_compose, ex06_options


class FileLockTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "example.lock"
        self.lock = filelock.FileLock(self.path, timeout=1)
        self.addCleanup(self.lock.release, force=True)

    def test_context_manager(self):
        self.assertFalse(self.lock.is_locked)
        with self.lock as held:
            self.assertIs(held, self.lock)
            self.assertEqual(held.lock_file, str(self.path))
            self.assertTrue(held.is_locked)
        self.assertFalse(self.lock.is_locked)

    def test_manual_acquire_release(self):
        self.lock.acquire()
        self.assertTrue(self.lock.is_locked)
        self.lock.release()
        self.assertFalse(self.lock.is_locked)
        self.assertEqual(self.lock.lock_counter, 0)

    def test_acquire_proxy_does_not_acquire_twice(self):
        with self.lock.acquire(timeout=0) as held:
            self.assertIs(held, self.lock)
            self.assertEqual(held.lock_counter, 1)
        self.assertEqual(self.lock.lock_counter, 0)

    def test_reentrant_lock_releases_one_level_at_a_time(self):
        with self.lock:
            with self.lock:
                self.assertEqual(self.lock.lock_counter, 2)
            self.assertEqual(self.lock.lock_counter, 1)
            self.assertTrue(self.lock.is_locked)
        self.assertFalse(self.lock.is_locked)

    def test_force_release_clears_all_levels(self):
        self.lock.acquire()
        self.lock.acquire()
        self.lock.release(force=True)
        self.assertEqual(self.lock.lock_counter, 0)
        with filelock.FileLock(self.path, blocking=False) as other:
            self.assertTrue(other.is_locked)

    def test_context_releases_after_exception(self):
        with self.assertRaisesRegex(RuntimeError, "操作中断"):
            with self.lock:
                raise RuntimeError("操作中断")
        self.assertFalse(self.lock.is_locked)
        with filelock.FileLock(self.path, blocking=False) as other:
            self.assertTrue(other.is_locked)

    def test_decorator_holds_lock_during_call(self):
        @self.lock
        def check_lock():
            return self.lock.is_locked

        self.assertTrue(check_lock())
        self.assertFalse(self.lock.is_locked)

    def test_nonblocking_contention_and_retry(self):
        other = filelock.FileLock(self.path, timeout=1)
        with self.lock:
            with self.assertRaises(filelock.Timeout) as caught:
                other.acquire(blocking=False)
            self.assertEqual(caught.exception.lock_file, str(self.path))
            self.assertTrue(self.lock.is_locked)
            self.assertFalse(other.is_locked)
        with other.acquire(blocking=False):
            self.assertTrue(other.is_locked)

    def test_timeout_overrides_apply_to_one_call(self):
        other = filelock.FileLock(self.path, timeout=1, poll_interval=0.05)
        with self.lock:
            with self.assertRaises(filelock.Timeout):
                other.acquire(timeout=0.03, poll_interval=0.005)
            self.assertEqual(other.lock_counter, 0)
        self.assertEqual(other.timeout, 1)
        self.assertEqual(other.poll_interval, 0.05)

    def test_singleton_reuses_instance_for_same_path(self):
        first = filelock.FileLock(self.path, is_singleton=True)
        second = filelock.FileLock(str(self.path), is_singleton=True)
        self.assertIs(first, second)
        self.assertIsNot(first, self.lock)

    def test_soft_lock_creates_and_removes_marker(self):
        with filelock.SoftFileLock(self.path, timeout=1) as soft:
            self.assertTrue(self.path.is_file())
            self.assertTrue(soft.is_lock_held_by_us)
        self.assertFalse(self.path.exists())

    def test_empty_path_fails_without_taking_lock(self):
        with chdir(self.path.parent):
            lock = filelock.FileLock("", timeout=0)
            with self.assertRaises(FileNotFoundError):
                lock.acquire()
            self.assertFalse(lock.is_locked)
            self.assertEqual(lock.lock_counter, 0)

    def test_none_path_is_rejected(self):
        with self.assertRaises(TypeError):
            filelock.FileLock(None)

    def test_empty_soft_marker_is_not_overwritten(self):
        # 空标记可能属于仍在写入的持有者。
        self.path.touch()
        other = filelock.SoftFileLock(self.path, timeout=0)
        with self.assertRaises(filelock.Timeout):
            other.acquire()
        self.assertFalse(other.is_locked)
        self.assertEqual(self.path.read_bytes(), b"")

    def test_none_acquire_options_inherit_nonblocking_default(self):
        other = filelock.FileLock(self.path, blocking=False)
        with self.lock:
            with self.assertRaises(filelock.Timeout):
                other.acquire(timeout=None, poll_interval=None, blocking=None)
        self.assertEqual(other.lock_counter, 0)
        with other.acquire(timeout=None, poll_interval=None, blocking=None):
            self.assertTrue(other.is_locked)

    def test_poll_interval_accepts_both_limits(self):
        for interval in (0, TIMEOUT_MAX):
            with self.subTest(interval=interval):
                with self.lock.acquire(timeout=0, poll_interval=interval):
                    self.assertTrue(self.lock.is_locked)
                self.assertFalse(self.lock.is_locked)

    def test_invalid_poll_intervals_leave_lock_usable(self):
        for interval in (-0.01, math.nan, math.inf, TIMEOUT_MAX + 1):
            with self.subTest(interval=interval):
                with self.assertRaises(ValueError):
                    self.lock.acquire(poll_interval=interval)
                self.assertEqual(self.lock.lock_counter, 0)
        with self.lock.acquire(timeout=0):
            self.assertTrue(self.lock.is_locked)

    def test_invalid_blocking_timeouts_are_rejected(self):
        # 超大整数无法转换为浮点秒数。
        for timeout in (math.nan, 10**400):
            with self.subTest(timeout=timeout):
                with self.assertRaises(ValueError):
                    self.lock.acquire(timeout=timeout, blocking=True)
                self.assertFalse(self.lock.is_locked)

    def test_empty_string_and_boolean_are_not_timeouts(self):
        for timeout in ("", False):
            with self.subTest(timeout=timeout):
                with self.assertRaises(TypeError):
                    self.lock.acquire(timeout=timeout)
                self.assertEqual(self.lock.lock_counter, 0)

    def test_release_without_a_hold_keeps_counter_at_zero(self):
        self.lock.release()
        self.lock.release(force=True)
        self.assertFalse(self.lock.is_locked)
        self.assertEqual(self.lock.lock_counter, 0)
        with self.lock:
            self.assertEqual(self.lock.lock_counter, 1)

    def test_invalid_blocking_preserves_existing_hold(self):
        with self.lock:
            for value in (1, "False"):
                with self.subTest(blocking=value):
                    with self.assertRaisesRegex(TypeError, "blocking"):
                        self.lock.acquire(blocking=value)
                    self.assertTrue(self.lock.is_locked)
                    self.assertEqual(self.lock.lock_counter, 1)
        self.assertFalse(self.lock.is_locked)

    def test_invalid_file_modes_are_rejected(self):
        # 权限必须是整数，限于 0o000 至 0o777，并允许所有者读写。
        for mode, error in (("600", TypeError), (True, TypeError), (0o1000, ValueError), (0o400, ValueError)):
            with self.subTest(mode=mode):
                with self.assertRaisesRegex(error, "mode"):
                    filelock.FileLock(self.path, mode=mode)
        self.assertFalse(self.path.exists())

    def test_unknown_error_policies_are_rejected(self):
        for option in ("context_error_policy", "close_error_policy"):
            with self.subTest(option=option):
                with self.assertRaisesRegex(ValueError, option):
                    filelock.FileLock(self.path, **{option: "unknown"})

    def test_singleton_rejects_conflicting_timeout(self):
        original = filelock.FileLock(self.path, is_singleton=True, timeout=1)
        with self.assertRaisesRegex(ValueError, "timeout"):
            filelock.FileLock(self.path, is_singleton=True, timeout=2)
        self.assertEqual(original.timeout, 1)
        self.assertIs(filelock.FileLock(self.path, is_singleton=True, timeout=1), original)

    def test_soft_lock_rejects_native_options(self):
        with self.assertRaisesRegex(ValueError, "preserve_lock_file"):
            filelock.SoftFileLock(self.path, preserve_lock_file=True)
        with self.assertRaisesRegex(ValueError, "on_acquired"):
            filelock.SoftFileLock(self.path, on_acquired=lambda fd: None)

    def test_soft_lock_rejects_directory_and_recovers(self):
        self.path.mkdir()
        soft = filelock.SoftFileLock(self.path, timeout=0)
        error = PermissionError if sys.platform == "win32" else IsADirectoryError
        with self.assertRaises(error):
            soft.acquire()
        self.assertFalse(soft.is_locked)
        self.assertEqual(soft.lock_counter, 0)
        self.path.rmdir()
        with soft:
            self.assertTrue(soft.is_locked)

    def test_blocking_descriptor_lock_rejects_zero_poll_interval(self):
        with self.path.open("w+b") as handle:
            with self.assertRaisesRegex(ValueError, "poll_interval"):
                filelock.lock_descriptor(handle.fileno(), blocking=True, poll_interval=0)
            self.assertFalse(handle.closed)

    @unittest.skipUnless(filelock.has_fcntl or sys.platform == "win32", "需要原生文件锁")
    def test_nonblocking_descriptor_returns_false_on_contention(self):
        with self.path.open("w+b") as first, self.path.open("r+b") as second:
            self.assertIs(filelock.lock_descriptor(first.fileno(), blocking=False), True)
            try:
                self.assertIs(filelock.lock_descriptor(second.fileno(), blocking=False), False)
            finally:
                filelock.unlock_descriptor(first.fileno())
            self.assertIs(filelock.lock_descriptor(second.fileno(), blocking=False), True)
            filelock.unlock_descriptor(second.fileno())


class ComposeExampleTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.report = Path(directory) / "sales.csv"

    def read_report(self):
        with self.report.open(encoding="utf-8", newline="") as stream:
            return list(csv.reader(stream))

    def test_concurrent_sales_write_one_header_and_preserve_duplicates(self):
        sales = [("彩笔, 12色", 3), ("橡皮", 4), ("橡皮", 4)]
        start = Barrier(len(sales))
        with ThreadPoolExecutor(max_workers=len(sales)) as pool:
            tasks = [pool.submit(ex05_compose.append_sale, self.report, sale, start) for sale in sales]
            for task in tasks:
                task.result()

        rows = self.read_report()
        self.assertEqual(rows[0], ["商品", "数量"])
        self.assertEqual(rows.count(rows[0]), 1)
        # 不依赖线程写入顺序，同时核对重复记录的数量。
        self.assertCountEqual(rows[1:], [[name, str(quantity)] for name, quantity in sales])

    def test_append_preserves_existing_rows_and_csv_quoting(self):
        self.report.write_text("商品,数量\n笔记本,2\n", encoding="utf-8")
        name = '彩笔, "简装"'
        ex05_compose.append_sale(self.report, (name, 5), Barrier(1))
        self.assertEqual(self.read_report(), [["商品", "数量"], ["笔记本", "2"], [name, "5"]])

    def test_sales_summary(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.assertEqual(output.getvalue().splitlines(), ["表头行数 = 1", "销售记录数 = 3", "销售总件数 = 9"])


class OptionsExampleTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "report.lock"

    def test_singleton_aliases_share_reentrant_hold(self):
        first = filelock.FileLock(self.path, is_singleton=True)
        second = filelock.FileLock(str(self.path), is_singleton=True)
        self.assertIs(first, second)
        with first:
            with second:
                self.assertEqual(first.lock_counter, 2)
            self.assertEqual(second.lock_counter, 1)
            self.assertTrue(first.is_locked)
        self.assertFalse(second.is_locked)
        self.assertEqual(first.lock_counter, 0)

    def test_third_check_cancels_only_waiter_and_allows_retry(self):
        holder = filelock.FileLock(self.path, is_singleton=True)
        waiter = filelock.FileLock(self.path, timeout=1, poll_interval=0.01)
        cancel = Mock(side_effect=[False, False, True])
        with holder:
            with self.assertRaises(filelock.Timeout) as caught:
                waiter.acquire(cancel_check=cancel)
            self.assertEqual(cancel.call_count, 3)
            self.assertEqual(caught.exception.lock_file, str(self.path))
            self.assertTrue(holder.is_locked)
            self.assertFalse(waiter.is_locked)
            self.assertEqual(waiter.lock_counter, 0)
        with waiter.acquire(blocking=False):
            self.assertTrue(waiter.is_locked)
        self.assertFalse(waiter.is_locked)

    def test_options_example_reports_cancellation_and_retry(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        lines = output.getvalue().splitlines()
        self.assertIn("第 3 次检查时取消等待，捕获 Timeout", lines)
        self.assertIn("取消后外层仍持锁 = True", lines)
        self.assertIn("外层释放后，竞争者取得锁 = True", lines)


class AsyncFileLockTests(unittest.IsolatedAsyncioTestCase):
    def test_thread_local_lock_rejects_executor(self):
        with TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "thread_local"):
                filelock.AsyncFileLock(Path(directory) / "async.lock", thread_local=True, run_in_executor=True)

    async def test_async_context_manager(self):
        with TemporaryDirectory() as directory:
            # 直接在事件循环中操作临时文件，单独验证异步上下文的获取和释放。
            lock = filelock.AsyncFileLock(Path(directory) / "async.lock", timeout=1, run_in_executor=False)
            async with lock:
                self.assertTrue(lock.is_locked)
            self.assertFalse(lock.is_locked)


if __name__ == "__main__":
    unittest.main()

"""使用 unittest 验证本仓库中 sniffio 的公开 API。"""

import asyncio
import logging
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import sniffio

if Path(sniffio.__file__).resolve() != ROOT / "sniffio" / "__init__.py":
    raise ImportError("测试需要使用本仓库中的 sniffio")

# 两个示例导入时都会修改 sys.path，将改动限制在导入期间。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class TestSniffio(unittest.TestCase):
    def test_sync_context_raises(self):
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()

    def test_asyncio_detection(self):
        async def check():
            self.assertEqual(sniffio.current_async_library(), "asyncio")
            await asyncio.sleep(0)
            self.assertEqual(sniffio.current_async_library(), "asyncio")

        asyncio.run(check())
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()

    def test_context_var_set_and_reset(self):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set("context-lib")
        try:
            self.assertEqual(sniffio.current_async_library(), "context-lib")
        finally:
            library_var.reset(token)
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()

    def test_thread_local_set_and_restore(self):
        previous = sniffio.thread_local.name
        sniffio.thread_local.name = "thread-lib"
        try:
            self.assertEqual(sniffio.current_async_library(), "thread-lib")
        finally:
            sniffio.thread_local.name = previous
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()

    def test_thread_local_overrides_context_var(self):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set("context-lib")
        self.addCleanup(library_var.reset, token)
        self.addCleanup(setattr, sniffio.thread_local, "name", sniffio.thread_local.name)
        sniffio.thread_local.name = "thread-lib"
        self.assertEqual(sniffio.current_async_library(), "thread-lib")

    def test_context_var_overrides_asyncio(self):
        async def check():
            library_var = sniffio.current_async_library_cvar
            token = library_var.set("context-lib")
            try:
                self.assertEqual(sniffio.current_async_library(), "context-lib")
            finally:
                library_var.reset(token)
            self.assertEqual(sniffio.current_async_library(), "asyncio")

        asyncio.run(check())


class TestSniffioBoundaries(unittest.TestCase):
    def setUp(self):
        local = sniffio.thread_local
        self.addCleanup(setattr, local, "name", local.name)
        local.name = None

    def set_context_name(self, name):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set(name)
        self.addCleanup(library_var.reset, token)

    def test_empty_context_name_is_returned(self):
        self.set_context_name("")
        self.assertEqual(sniffio.current_async_library(), "")

    def test_empty_thread_name_overrides_context(self):
        self.set_context_name("context-lib")
        sniffio.thread_local.name = ""
        self.assertEqual(sniffio.current_async_library(), "")

    def test_none_thread_name_falls_back_to_context(self):
        self.set_context_name("context-lib")
        sniffio.thread_local.name = "thread-lib"
        self.assertEqual(sniffio.current_async_library(), "thread-lib")
        sniffio.thread_local.name = None
        self.assertEqual(sniffio.current_async_library(), "context-lib")

    def test_none_context_name_masks_previous_value(self):
        self.set_context_name("context-lib")
        self.set_context_name(None)
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()

    def test_none_context_name_falls_back_to_asyncio(self):
        self.set_context_name(None)

        async def check():
            self.assertEqual(sniffio.current_async_library(), "asyncio")

        asyncio.run(check())

    def test_long_unicode_name_is_preserved(self):
        name = "  " + "异步库-" * 4096 + "\t"
        self.set_context_name(name)
        self.assertEqual(sniffio.current_async_library(), name)


class TestMarkerPrecedence(unittest.IsolatedAsyncioTestCase):
    async def test_marker_combinations_in_asyncio(self):
        # 每行依次为线程标记、上下文标记、预期检测结果。
        cases = [
            (None, None, "asyncio"),
            (None, "", ""),
            (None, "上下文库", "上下文库"),
            ("", None, ""),
            ("", "", ""),
            ("", "上下文库", ""),
            ("线程库", None, "线程库"),
            ("线程库", "", "线程库"),
            ("线程库", "上下文库", "线程库"),
        ]
        library_var = sniffio.current_async_library_cvar
        for thread_name, context_name, expected in cases:
            with self.subTest(thread_name=thread_name, context_name=context_name):
                token = library_var.set(context_name)
                try:
                    with patch.object(sniffio.thread_local, "name", thread_name):
                        self.assertEqual(sniffio.current_async_library(), expected)
                finally:
                    library_var.reset(token)
                self.assertEqual(sniffio.current_async_library(), "asyncio")


class TestSniffioErrors(unittest.TestCase):
    def test_rejects_positional_argument(self):
        with self.assertRaises(TypeError):
            sniffio.current_async_library("asyncio")

    def test_rejects_keyword_argument(self):
        with self.assertRaises(TypeError):
            sniffio.current_async_library(name="asyncio")

    # 以下两个测试记录当前实现对非字符串标记的行为，超出了类型注解约定。
    def test_non_string_context_name_is_returned_unchanged(self):
        library_var = sniffio.current_async_library_cvar
        invalid_name = 0
        token = library_var.set(invalid_name)
        self.addCleanup(library_var.reset, token)
        self.assertIs(sniffio.current_async_library(), invalid_name)

    def test_non_string_thread_name_is_returned_unchanged(self):
        local = sniffio.thread_local
        self.addCleanup(setattr, local, "name", local.name)
        invalid_name = b"asyncio"
        local.name = invalid_name
        self.assertIs(sniffio.current_async_library(), invalid_name)

    def test_invalid_reset_token_preserves_context(self):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set("context-lib")
        self.addCleanup(library_var.reset, token)
        with self.assertRaises(TypeError):
            library_var.reset(None)
        self.assertEqual(sniffio.current_async_library(), "context-lib")

    def test_reused_reset_token_raises(self):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set("context-lib")
        library_var.reset(token)
        with self.assertRaises(RuntimeError):
            library_var.reset(token)
        with self.assertRaises(sniffio.AsyncLibraryNotFoundError):
            sniffio.current_async_library()


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        self.output = StringIO()
        handler = logging.StreamHandler(self.output)
        handler.addFilter(ex05_compose.AsyncLibraryFilter())
        handler.setFormatter(logging.Formatter("[%(library)s] %(message)s"))
        self.logger = logging.Logger("test.inventory", level=logging.INFO)
        self.logger.addHandler(handler)
        self.addCleanup(handler.close)

    def test_log_labels_change_with_context(self):
        self.logger.info("开始")
        asyncio.run(ex05_compose.process_batch(self.logger, [2, 5, 7]))
        self.logger.info("完成")
        self.assertEqual(self.output.getvalue().splitlines(), [
            "[sync] 开始",
            "[asyncio] 收到 3 条入库记录",
            "[asyncio] 入库总数为 14 件",
            "[sync] 完成",
        ])

    def test_empty_batch(self):
        asyncio.run(ex05_compose.process_batch(self.logger, []))
        self.assertEqual(self.output.getvalue().splitlines(), [
            "[asyncio] 收到 0 条入库记录",
            "[asyncio] 入库总数为 0 件",
        ])

    def test_filter_uses_custom_library_name(self):
        library_var = sniffio.current_async_library_cvar
        token = library_var.set("custom-lib")
        self.addCleanup(library_var.reset, token)
        self.logger.info("已标记")
        self.assertEqual(self.output.getvalue().strip(), "[custom-lib] 已标记")


class TestEx06Options(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        with redirect_stdout(StringIO()) as output:
            await ex06_options.main()
        self.lines = output.getvalue().splitlines()

    def test_fallback_only_applies_when_unset(self):
        self.assertIn("初始 get()： None", self.lines)
        self.assertIn("初始状态：get(备用值)=未设置，检测结果=asyncio", self.lines)
        self.assertIn("set(None)：get(备用值)=None，检测结果=asyncio", self.lines)

    def test_explicit_name_overrides_fallback_and_detection(self):
        self.assertIn("set('demo-lib')：get(备用值)=demo-lib，检测结果=demo-lib", self.lines)

    async def test_reset_restores_unset_context(self):
        self.assertIn("重置后：get(备用值)=未设置，检测结果=asyncio", self.lines)
        self.assertEqual(sniffio.current_async_library_cvar.get("unset"), "unset")
        self.assertEqual(sniffio.current_async_library(), "asyncio")


if __name__ == "__main__":
    unittest.main()

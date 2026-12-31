"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import io
import logging
import sys
import unittest
from unittest.mock import patch

import verboselogs

# 示例导入时会修改 sys.path，限制改动只在导入期间生效。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class VerboseLoggerTests(unittest.TestCase):
    def setUp(self):
        self.logger = verboselogs.VerboseLogger("demo")

    def test_direct_construction(self):
        self.assertIsInstance(self.logger, logging.Logger)
        self.assertIs(self.logger.parent, logging.getLogger())
        self.assertEqual(self.logger.level, logging.NOTSET)

    def test_custom_methods(self):
        with self.assertLogs(self.logger, level=verboselogs.SPAM) as logs:
            self.logger.spam("输入数据")
            self.logger.verbose("开始计算")
            self.logger.notice("结果为 %d", 6)
            self.logger.success("计算完成")
        self.assertEqual(logs.output, [
            "SPAM:demo:输入数据",
            "VERBOSE:demo:开始计算",
            "NOTICE:demo:结果为 6",
            "SUCCESS:demo:计算完成",
        ])

    def test_threshold_includes_equal_and_higher_levels(self):
        with self.assertLogs(self.logger, level="NOTICE") as logs:
            self.logger.spam("跟踪")
            self.logger.verbose("详情")
            self.logger.info("信息")
            self.logger.notice("通知")
            self.logger.warning("警告")
            self.logger.success("成功")
        self.assertEqual([r.levelno for r in logs.records], [25, 30, 35])

    def test_extra_fields_and_formatting(self):
        with self.assertLogs(self.logger, level="VERBOSE") as logs:
            self.logger.verbose("进度 %d%%", 50, extra={"batch": 3})
        record, = logs.records
        self.assertEqual(record.getMessage(), "进度 50%")
        self.assertEqual(record.batch, 3)


class VerboseLoggerEdgeTests(unittest.TestCase):
    def setUp(self):
        self.logger = verboselogs.VerboseLogger("edge")

    def test_empty_message_still_emits_a_record(self):
        with self.assertLogs(self.logger, level="VERBOSE") as logs:
            self.logger.verbose("")
        self.assertEqual(logs.output, ["VERBOSE:edge:"])

    def test_none_message_is_rendered_as_text(self):
        with self.assertLogs(self.logger, level="NOTICE") as logs:
            self.logger.notice(None)
        self.assertEqual(logs.output, ["NOTICE:edge:None"])

    def test_literal_percent_and_unicode_without_arguments(self):
        with self.assertLogs(self.logger, level="SUCCESS") as logs:
            self.logger.success("进度 100% ✓")
        self.assertEqual(logs.output, ["SUCCESS:edge:进度 100% ✓"])

    def test_invalid_levels_leave_threshold_unchanged(self):
        self.logger.setLevel("VERBOSE")
        for value, error in (("", ValueError), ("verbose", ValueError), (None, TypeError)):
            with self.subTest(value=value):
                with self.assertRaises(error):
                    self.logger.setLevel(value)
                self.assertEqual(self.logger.level, verboselogs.VERBOSE)

    def test_notset_inherits_parent_threshold(self):
        self.logger.parent = logging.Logger("parent", level=verboselogs.NOTICE)
        self.assertEqual(self.logger.getEffectiveLevel(), verboselogs.NOTICE)
        self.assertFalse(self.logger.isEnabledFor(verboselogs.VERBOSE))
        self.assertTrue(self.logger.isEnabledFor(verboselogs.NOTICE))

    def test_extremely_low_threshold_allows_spam(self):
        with self.assertLogs(self.logger, level=-(2**63)) as logs:
            self.logger.spam("跟踪")
        self.assertEqual(logs.output, ["SPAM:edge:跟踪"])

    def test_extremely_high_threshold_blocks_all_custom_levels(self):
        with self.assertNoLogs(self.logger, level=2**63):
            self.logger.spam("跟踪")
            self.logger.verbose("详情")
            self.logger.notice("通知")
            self.logger.success("成功")


class VerboseLoggerErrorTests(unittest.TestCase):
    def setUp(self):
        self.logger = verboselogs.VerboseLogger("errors", level=verboselogs.SPAM)

    def test_constructor_rejects_invalid_levels(self):
        for level, error in (("UNKNOWN_LEVEL", ValueError), (15.5, TypeError)):
            with self.subTest(level=level):
                with self.assertRaises(error):
                    verboselogs.VerboseLogger("invalid", level=level)

    def test_enabled_methods_reject_unknown_keyword(self):
        for name in ("spam", "verbose", "notice", "success"):
            with self.subTest(method=name):
                method = getattr(self.logger, name)
                with self.assertRaises(TypeError):
                    method("测试", unknown_option=True)

    def test_extra_cannot_overwrite_record_fields(self):
        for key in ("levelname", "message"):
            with self.subTest(key=key):
                with self.assertRaises(KeyError):
                    self.logger.notice("测试", extra={key: "替换值"})

    def test_filtered_message_skips_invalid_extra(self):
        # 级别被过滤时不会创建日志记录，也不会检查 extra 中的保留字段。
        with self.assertNoLogs(self.logger, level=logging.WARNING):
            result = self.logger.notice("测试", extra={"levelname": "替换值"})
        self.assertIsNone(result)

    @patch.dict(logging._levelToName)
    @patch.dict(logging._nameToLevel)
    def test_add_log_level_rejects_invalid_arguments(self):
        # 非字符串名称可能在设置模块属性前已写入映射，测试后还原。
        for value, name in (([], "INVALID_LEVEL"), (18, None)):
            with self.subTest(value=value, name=name):
                with self.assertRaises(TypeError):
                    verboselogs.add_log_level(value, name)


class LoggingIntegrationTests(unittest.TestCase):
    def test_registered_levels(self):
        levels = {"SPAM": 5, "VERBOSE": 15, "NOTICE": 25, "SUCCESS": 35}
        for name, number in levels.items():
            with self.subTest(level=name):
                self.assertEqual(getattr(verboselogs, name), number)
                self.assertEqual(getattr(logging, name), number)
                self.assertEqual(logging.getLevelName(number), name)
                self.assertEqual(logging.getLevelName(name), number)

    def test_install_only_affects_new_loggers(self):
        self.addCleanup(logging.setLoggerClass, logging.getLoggerClass())
        with patch.dict(logging.Logger.manager.loggerDict, clear=True):
            logging.setLoggerClass(logging.Logger)
            existing = logging.getLogger("before")
            verboselogs.install()
            self.assertIs(logging.getLoggerClass(), verboselogs.VerboseLogger)
            self.assertIs(logging.getLogger("before"), existing)
            self.assertNotIsInstance(existing, verboselogs.VerboseLogger)
            self.assertIsInstance(logging.getLogger("after"), verboselogs.VerboseLogger)

    # logging 没有注销级别的公开接口，测试后还原两个映射和模块属性。
    @patch.dict(logging._levelToName)
    @patch.dict(logging._nameToLevel)
    @patch.object(logging, "LOCAL_TEST", None, create=True)
    def test_add_log_level(self):
        verboselogs.add_log_level(18, "LOCAL_TEST")
        self.assertEqual(logging.LOCAL_TEST, 18)
        self.assertEqual(logging.getLevelName(18), "LOCAL_TEST")
        self.assertEqual(logging.getLevelName("LOCAL_TEST"), 18)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.logger = verboselogs.VerboseLogger("inventory")

    def test_sample_inventory(self):
        stream = io.StringIO(ex05_compose.INVENTORY)
        with self.assertLogs(self.logger, level="VERBOSE") as logs:
            result = ex05_compose.check_inventory(stream, self.logger)
        self.assertEqual(result, (15, 1))
        self.assertEqual([r.levelname for r in logs.records], [
            "VERBOSE", "VERBOSE", "NOTICE", "WARNING", "VERBOSE", "NOTICE",
        ])

    def test_restock_only_below_threshold(self):
        stream = io.StringIO("商品,库存\n笔,0\n纸,4\n尺,5\n")
        with self.assertLogs(self.logger, level="NOTICE") as logs:
            result = ex05_compose.check_inventory(stream, self.logger)
        self.assertEqual(result, (9, 0))
        self.assertEqual(logs.output, [
            "NOTICE:inventory:笔需要补货",
            "NOTICE:inventory:纸需要补货",
        ])

    def test_invalid_quantities_warn_and_processing_continues(self):
        stream = io.StringIO("商品,库存\n笔,-1\n纸,\n尺,未知\n书,8\n")
        with self.assertLogs(self.logger, level="NOTICE") as logs:
            result = ex05_compose.check_inventory(stream, self.logger)
        self.assertEqual(result, (8, 3))
        self.assertEqual(logs.output, [
            "WARNING:inventory:第 2 行：笔的库存无效，已跳过",
            "WARNING:inventory:第 3 行：纸的库存无效，已跳过",
            "WARNING:inventory:第 4 行：尺的库存无效，已跳过",
        ])

    def test_header_only_inventory(self):
        with self.assertNoLogs(self.logger, level="SPAM"):
            result = ex05_compose.check_inventory(io.StringIO("商品,库存\n"), self.logger)
        self.assertEqual(result, (0, 0))


class LogProgressTests(unittest.TestCase):
    def setUp(self):
        self.logger = verboselogs.VerboseLogger("options")

    def test_extra_carries_each_batch(self):
        with self.assertLogs(self.logger, level="SPAM") as logs:
            ex06_options.log_progress(self.logger, batch="A12")
            ex06_options.log_progress(self.logger, batch="B34")
        self.assertEqual([r.batch for r in logs.records], ["A12"] * 3 + ["B34"] * 3)
        self.assertEqual([r.levelno for r in logs.records], [verboselogs.NOTICE] * 6)

    def test_stacklevel_identifies_callers(self):
        with self.assertLogs(self.logger, level="NOTICE") as logs:
            ex06_options.log_progress(self.logger, batch="B01")
        # 此处第三层是直接调用 log_progress 的测试方法。
        self.assertEqual([r.funcName for r in logs.records], [
            "notice", "log_progress", self._testMethodName,
        ])
        self.assertEqual([r.getMessage() for r in logs.records], [
            f"开始处理（stacklevel={depth}）" for depth in (1, 2, 3)
        ])


class UnicodeLogTests(unittest.TestCase):
    def test_utf8_output_and_lengths(self):
        # 原文、Unicode 码点数、UTF-8 字节数。两种写法的 é 看起来相同，长度不同。
        cases = [
            ("", 0, 0),
            ("100%", 4, 4),
            ("中文", 2, 6),
            ("é", 1, 2),
            ("e\u0301", 2, 3),
            ("🌍", 1, 4),
            ("👩\u200d💻", 3, 11),
            ("中文 Café 🌍", 9, 17),
        ]
        for text, code_points, byte_count in cases:
            with self.subTest(text=text):
                expected = (
                    f"VERBOSE [多语言] 原文：{text}\n"
                    f"NOTICE [多语言] 原文有 {code_points} 个码点，UTF-8 编码占 {byte_count} 字节\n"
                )
                self.assertEqual(ex07_unicode.log_text(text), expected.encode("utf-8"))


if __name__ == "__main__":
    unittest.main()

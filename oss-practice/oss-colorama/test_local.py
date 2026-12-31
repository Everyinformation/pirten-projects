"""在项目根目录运行 python3 -I -B -S test_local.py -v。"""

import logging
import runpy
import sys
import unittest
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(ROOT), *sys.path]):
    import colorama
    from colorama import AnsiToWin32, Back, Cursor, Fore, Style
    from examples_local.ex05_compose import LevelFormatter, check_stock
    from examples_local.ex07_unicode import strip_ansi

if Path(colorama.__file__).resolve() != ROOT / "colorama" / "__init__.py":
    raise ImportError("测试必须使用项目根目录下的 colorama")


class FormattingTests(unittest.TestCase):
    def test_colored_text_and_reset(self):
        text = Fore.WHITE + Back.BLUE + Style.BRIGHT + "完成" + Style.RESET_ALL
        self.assertEqual(text, "\x1b[37m\x1b[44m\x1b[1m完成\x1b[0m")

    def test_independent_resets(self):
        self.assertEqual(Fore.RESET, "\x1b[39m")
        self.assertEqual(Back.RESET, "\x1b[49m")
        self.assertEqual(Style.NORMAL, "\x1b[22m")

    def test_relative_cursor_movement(self):
        self.assertEqual(Cursor.UP(), "\x1b[1A")
        self.assertEqual(Cursor.DOWN(2), "\x1b[2B")
        self.assertEqual(Cursor.FORWARD(3), "\x1b[3C")
        self.assertEqual(Cursor.BACK(4), "\x1b[4D")

    def test_cursor_position_uses_row_then_column(self):
        self.assertEqual(Cursor.POS(x=7, y=3), "\x1b[3;7H")

    def test_cursor_encodes_zero_and_large_distances(self):
        # 只检查生成的字符串，不向终端发送光标指令。
        self.assertEqual(Cursor.UP(0), "\x1b[0A")
        self.assertEqual(Cursor.FORWARD(2**32), "\x1b[4294967296C")


class StreamTests(unittest.TestCase):
    def test_strip_preserves_text_and_whitespace(self):
        output = StringIO()
        stream = AnsiToWin32(output, strip=True, convert=False).stream
        print(Fore.GREEN + "完成\t✓" + Style.RESET_ALL, file=stream)
        self.assertEqual(output.getvalue(), "完成\t✓\n")

    def test_passthrough_preserves_ansi(self):
        output = StringIO()
        stream = AnsiToWin32(output, strip=False, convert=False).stream
        stream.write(Fore.RED + "错误" + Style.RESET_ALL)
        self.assertEqual(output.getvalue(), "\x1b[31m错误\x1b[0m")


class StripEdgeTests(unittest.TestCase):
    def setUp(self):
        self.output = StringIO()
        self.stream = AnsiToWin32(self.output, strip=True, convert=False).stream

    def test_empty_and_style_only_writes_produce_no_text(self):
        for text in ("", Fore.RED + Style.BRIGHT + Style.RESET_ALL):
            with self.subTest(text=text):
                self.stream.write(text)
                self.assertEqual(self.output.getvalue(), "")

    def test_non_text_input_is_rejected_without_partial_output(self):
        for value in (None, b"bytes"):
            with self.subTest(value=value), self.assertRaises(TypeError):
                self.stream.write(value)
        self.stream.write("正常")
        self.assertEqual(self.output.getvalue(), "正常")

    def test_incomplete_escape_is_preserved(self):
        self.stream.write("正文\x1b[31")
        self.assertEqual(self.output.getvalue(), "正文\x1b[31")

    def test_split_color_code_is_not_reassembled(self):
        self.stream.write("\x1b[31")
        self.stream.write("m正文" + Style.RESET_ALL)
        self.assertEqual(self.output.getvalue(), "\x1b[31m正文")

    def test_long_unicode_text_is_not_truncated(self):
        text = "中文\t✓\n" * 20_000
        self.stream.write(Fore.GREEN + text + Style.RESET_ALL)
        self.assertEqual(self.output.getvalue(), text)


class StreamErrorTests(unittest.TestCase):
    def test_write_to_closed_stream_raises_value_error(self):
        output = StringIO()
        stream = AnsiToWin32(output, strip=True, convert=False).stream
        output.close()
        with self.assertRaises(ValueError):
            stream.write(Fore.RED + "错误")

    def test_binary_stream_rejects_text_without_writing_bytes(self):
        output = BytesIO()
        stream = AnsiToWin32(output, strip=True, convert=False).stream
        with self.assertRaises(TypeError):
            stream.write(Fore.RED + "错误")
        self.assertEqual(output.getvalue(), b"")

    def test_malformed_color_code_does_not_block_later_valid_codes(self):
        output = StringIO()
        stream = AnsiToWin32(output, strip=True, convert=False).stream
        stream.write("甲\x1b[-1m乙" + Fore.GREEN + "丙" + Style.RESET_ALL)
        self.assertEqual(output.getvalue(), "甲\x1b[-1m乙丙")

    def test_unknown_style_is_ignored_during_conversion(self):
        output = StringIO()
        # 模拟 Windows 控制台，检查未知样式码不会触发控制台操作。
        with patch("colorama.ansitowin32.winterm") as terminal:
            stream = AnsiToWin32(output, convert=True).stream
            stream.write("甲\x1b[999m乙")
            self.assertEqual(terminal.method_calls, [])
            stream.write(Style.RESET_ALL)
            terminal.reset_all.assert_called_once_with(on_stderr=False)
        self.assertEqual(output.getvalue(), "甲乙")


class InitializationTests(unittest.TestCase):
    def setUp(self):
        # 用内存流隔离每个用例，清理 init 注册的退出回调和缓存状态。
        self.stdout = StringIO()
        self.stderr = StringIO()
        streams = patch.multiple(sys, stdout=self.stdout, stderr=self.stderr)
        streams.start()
        self.addCleanup(streams.stop)
        self.addCleanup(colorama.initialise._wipe_internal_state_for_tests)

    def test_init_strips_redirected_output_by_default(self):
        colorama.init()
        print(Fore.GREEN + "完成" + Style.RESET_ALL)
        print(Fore.RED + "错误" + Style.RESET_ALL, file=sys.stderr)
        self.assertEqual(self.stdout.getvalue(), "完成\n")
        self.assertEqual(self.stderr.getvalue(), "错误\n")

    def test_autoreset_after_each_write(self):
        colorama.init(autoreset=True, strip=False)
        sys.stdout.write(Fore.YELLOW + "[提示]")
        sys.stdout.write(" 正文")
        self.assertEqual(self.stdout.getvalue(), "\x1b[33m[提示]\x1b[0m 正文\x1b[0m")

    def test_autoreset_even_on_empty_write(self):
        colorama.init(autoreset=True, strip=False)
        sys.stdout.write("")
        self.assertEqual(self.stdout.getvalue(), Style.RESET_ALL)

    def test_missing_stdout_does_not_disable_stderr(self):
        with patch.object(sys, "stdout", None):
            with colorama.colorama_text(strip=True):
                self.assertIsNone(sys.stdout)
                print(Fore.RED + "错误" + Style.RESET_ALL, file=sys.stderr)
            self.assertIsNone(sys.stdout)
            self.assertIs(sys.stderr, self.stderr)
            self.assertEqual(self.stderr.getvalue(), "错误\n")

    def test_wrap_false_keeps_original_streams(self):
        colorama.init(wrap=False)
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)

    def test_wrap_false_rejects_incompatible_options(self):
        for option in ("autoreset", "strip", "convert"):
            with self.subTest(option=option), self.assertRaises(ValueError):
                colorama.init(wrap=False, **{option: True})

    def test_failed_init_preserves_previous_configuration(self):
        colorama.init(strip=True)
        wrapped_out, wrapped_err = sys.stdout, sys.stderr
        colorama.deinit()
        with self.assertRaises(ValueError):
            colorama.init(wrap=False, autoreset=True)
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)
        colorama.reinit()
        self.assertIs(sys.stdout, wrapped_out)
        self.assertIs(sys.stderr, wrapped_err)

    def test_colorama_text_rejects_unknown_option_before_entering(self):
        with self.assertRaises(TypeError):
            with colorama.colorama_text(autoresett=True):
                self.fail("无效参数应在进入上下文前被拒绝")
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)

    def test_broken_pipe_propagates_and_restores_streams(self):
        with patch.object(self.stdout, "write", side_effect=BrokenPipeError):
            with self.assertRaises(BrokenPipeError):
                with colorama.colorama_text(strip=True):
                    sys.stdout.write(Fore.RED + "错误")
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)
        self.assertEqual(self.stdout.getvalue(), "")

    def test_deinit_and_reinit_reuse_wrapped_streams(self):
        colorama.init(strip=True)
        wrapped_out, wrapped_err = sys.stdout, sys.stderr
        self.assertIsNot(wrapped_out, self.stdout)
        self.assertIsNot(wrapped_err, self.stderr)
        colorama.deinit()
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)
        colorama.reinit()
        self.assertIs(sys.stdout, wrapped_out)
        self.assertIs(sys.stderr, wrapped_err)

    def test_colorama_text_restores_streams_on_exception(self):
        with self.assertRaises(RuntimeError):
            with colorama.colorama_text(strip=True):
                print(Fore.YELLOW + "预警" + Style.RESET_ALL)
                raise RuntimeError("模拟异常")
        self.assertEqual(self.stdout.getvalue(), "预警\n")
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)

    def test_just_fix_leaves_redirected_streams_unchanged(self):
        colorama.just_fix_windows_console()
        colorama.just_fix_windows_console()
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)


class ComposeExampleTests(unittest.TestCase):
    def setUp(self):
        # 独立的日志器不改变根日志器的级别或输出目标。
        self.logger = logging.Logger("inventory")

    def test_stock_levels_and_line_numbers(self):
        with self.assertLogs(self.logger) as logs:
            check_stock(['{"stock": 12}', '{"stock": 0}'], self.logger)
        self.assertEqual(logs.output, [
            "INFO:inventory:第 1 行库存 12 件",
            "WARNING:inventory:第 2 行库存不足，需补货",
        ])

    def test_malformed_json_does_not_stop_next_record(self):
        with self.assertLogs(self.logger) as logs:
            check_stock(['{"stock": }', '{"stock": 5}'], self.logger)
        self.assertEqual(logs.output, [
            "ERROR:inventory:第 1 行 JSON 格式错误",
            "INFO:inventory:第 2 行库存 5 件",
        ])

    def test_invalid_stock_is_reported_as_an_error(self):
        for line in (
            '{}', '[]', '{"stock": null}', '{"stock": -1}',
            '{"stock": true}', '{"stock": 1.5}', '{"stock": "3"}',
        ):
            with self.subTest(line=line):
                with self.assertLogs(self.logger) as logs:
                    check_stock([line], self.logger)
                self.assertEqual(logs.output, ["ERROR:inventory:第 1 行库存必须是非负整数"])

    def test_formatter_colors_only_known_level_labels(self):
        formatter = LevelFormatter()
        for level, label in (
            (logging.INFO, "\x1b[32m[INFO]\x1b[0m"),
            (logging.WARNING, "\x1b[33m[WARNING]\x1b[0m"),
            (logging.ERROR, "\x1b[31m[ERROR]\x1b[0m"),
            (logging.DEBUG, "[DEBUG]"),
        ):
            with self.subTest(level=level):
                record = logging.LogRecord("inventory", level, "", 0, "库存 %d 件", (5,), None)
                self.assertEqual(formatter.format(record), label + " 库存 5 件")


class OptionsExampleTests(unittest.TestCase):
    def setUp(self):
        self.stdout = StringIO()
        self.stderr = StringIO()
        # 示例会修改导入路径并调用 init，执行后恢复测试环境。
        streams = patch.multiple(sys, path=sys.path.copy(), stdout=self.stdout, stderr=self.stderr)
        streams.start()
        self.addCleanup(streams.stop)
        self.addCleanup(colorama.initialise._wipe_internal_state_for_tests)

    def run_example(self):
        script = ROOT / "examples_local" / "ex06_options.py"
        runpy.run_path(str(script), run_name="__main__")

    def test_wrap_false_preserves_both_standard_streams(self):
        self.run_example()
        self.assertEqual(self.stdout.getvalue().splitlines()[:2], [
            "stdout 保持原样 True",
            "stderr 保持原样 True",
        ])
        self.assertIs(sys.stdout, self.stdout)
        self.assertIs(sys.stderr, self.stderr)
        self.assertEqual(self.stderr.getvalue(), "")

    def test_autoreset_only_adds_a_reset_when_ansi_is_preserved(self):
        self.run_example()
        self.assertEqual(self.stdout.getvalue().splitlines()[2:], [
            r"strip=False -> '\x1b[36m同步完成\x1b[0m'",
            "strip=True -> '同步完成'",
        ])

    def test_deinit_runs_even_if_output_fails(self):
        with patch.object(colorama, "deinit", wraps=colorama.deinit) as deinit:
            with patch.object(self.stdout, "write", side_effect=BrokenPipeError):
                with self.assertRaises(BrokenPipeError):
                    self.run_example()
            deinit.assert_called_once_with()


class UnicodeExampleTests(unittest.TestCase):
    def test_strip_ansi_preserves_unicode_across_styles(self):
        texts = ("你好，Colorama！", "Caf\u00e9", "Cafe\u0301", "👩\u200d💻", "警告\t⚠️\n")
        styles = {
            "前景色": Fore.CYAN,
            "背景色": Back.BLUE,
            "高亮白字": Style.BRIGHT + Fore.WHITE,
            "扩展亮色": Fore.LIGHTYELLOW_EX + Back.LIGHTBLACK_EX,
        }
        for text in texts:
            for name, prefix in styles.items():
                with self.subTest(text=ascii(text), style=name):
                    self.assertEqual(strip_ansi(prefix + text + Style.RESET_ALL), text)

    def test_strip_ansi_preserves_code_points_around_style_changes(self):
        # 在同一个可见字符的码位之间切换颜色，去色后应恢复原始序列。
        for left, right in (
            ("e", "\u0301"),
            ("👩\u200d", "💻"),
            ("✈", "\ufe0f"),
        ):
            with self.subTest(text=ascii(left + right)):
                colored = Fore.GREEN + left + Fore.YELLOW + right + Style.RESET_ALL
                self.assertEqual(strip_ansi(colored), left + right)


if __name__ == "__main__":
    unittest.main()

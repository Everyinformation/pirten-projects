"""用 unittest 验证 docopt 的基本用法和公开参数。"""

import ast
import io
import json
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from docopt import DocoptExit, DocoptLanguageError, docopt


class BasicUsageTests(unittest.TestCase):
    usage = """Usage: report [options] [<file>]

Options:
  -v --verbose       显示详细信息
  -f --format=TYPE   输出格式 [default: text]
"""

    def test_optional_arguments_use_defaults(self):
        args = docopt(self.usage, argv=[])
        self.assertEqual(args, {"--verbose": False, "--format": "text", "<file>": None})

    def test_short_options_use_long_keys(self):
        args = docopt(self.usage, argv=["-v", "-f", "csv", "demo.txt"])
        self.assertEqual(args, {"--verbose": True, "--format": "csv", "<file>": "demo.txt"})

    def test_long_option_after_positional_argument(self):
        args = docopt(self.usage, argv=["demo.txt", "--format=json"])
        self.assertEqual(args["--format"], "json")
        self.assertEqual(args["<file>"], "demo.txt")

    def test_command_alternatives(self):
        args = docopt("Usage: tasks (add | remove) <task>", argv=["add", "build"])
        self.assertEqual(args, {"add": True, "remove": False, "<task>": "build"})

    def test_repeated_arguments_keep_order(self):
        args = docopt("Usage: join <word>...", argv=["red", "blue", "red"])
        self.assertEqual(args["<word>"], ["red", "blue", "red"])

    def test_repeated_flag_is_counted(self):
        args = docopt("Usage: report [-v...]", argv=["-vv"])
        self.assertEqual(args["-v"], 2)

    def test_required_argument_missing(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: report <file>", argv=[])


class DocoptParameterTests(unittest.TestCase):
    def test_argv_defaults_to_current_command_line(self):
        with patch.object(sys, "argv", ["report", "demo.txt"]):
            args = docopt("Usage: report <file>")
        self.assertEqual(args, {"<file>": "demo.txt"})

    def test_options_first_keeps_trailing_option_as_text(self):
        args = docopt("Usage: run [--verbose] <arg>...",
                      argv=["build", "--verbose"], options_first=True)
        self.assertEqual(args, {"--verbose": False, "<arg>": ["build", "--verbose"]})

    def test_help_prints_usage_and_exits(self):
        usage = "Usage: report [--help]"
        with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as exit_info:
            docopt(usage, argv=["--help"])
        self.assertIsNone(exit_info.exception.code)
        self.assertEqual(output.getvalue(), usage + "\n")

    def test_help_can_be_handled_by_caller(self):
        args = docopt("Usage: report [--help]", argv=["--help"], help=False)
        self.assertIs(args["--help"], True)

    def test_version_prints_supplied_value_and_exits(self):
        with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as exit_info:
            docopt("Usage: report [--version]", argv=["--version"], version="report 1.0")
        self.assertIsNone(exit_info.exception.code)
        self.assertEqual(output.getvalue(), "report 1.0\n")


class BoundaryTests(unittest.TestCase):
    def test_empty_usage_text_is_invalid(self):
        with self.assertRaises(DocoptLanguageError):
            docopt("", argv=[])

    def test_none_and_empty_argv_are_distinct(self):
        usage = "Usage: report [<file>]"
        with patch.object(sys, "argv", ["report", "demo.txt"]):
            self.assertEqual(docopt(usage, argv=None)["<file>"], "demo.txt")
            self.assertIsNone(docopt(usage, argv=[])["<file>"])

    def test_empty_string_satisfies_required_argument(self):
        args = docopt("Usage: echo <text>", argv=[""])
        self.assertEqual(args["<text>"], "")

    def test_empty_option_value_is_distinct_from_absent_option(self):
        usage = "Usage: join [--sep=TEXT]"
        self.assertIsNone(docopt(usage, argv=[])["--sep"])
        self.assertEqual(docopt(usage, argv=["--sep="])["--sep"], "")

    def test_missing_option_value_is_rejected(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: join [--sep=TEXT]", argv=["--sep"])

    def test_zero_repetitions_return_empty_list_and_zero_count(self):
        args = docopt("Usage: report [-v...] [<file>...]", argv=[])
        self.assertEqual(args["<file>"], [])
        self.assertIs(type(args["-v"]), int)
        self.assertEqual(args["-v"], 0)

    def test_double_dash_preserves_option_like_arguments(self):
        args = docopt("Usage: echo [-v] [--] <text>...", argv=["--", "-v", "-42"])
        self.assertIs(args["-v"], False)
        self.assertEqual(args["<text>"], ["-v", "-42"])

    def test_long_unicode_argument_is_preserved(self):
        text = "中文 & * " * 10_000
        args = docopt("Usage: echo <text>", argv=[text])
        self.assertEqual(args["<text>"], text)

    def test_many_stacked_flags_are_counted(self):
        count = 1_000
        args = docopt("Usage: report [-v...]", argv=["-" + "v" * count])
        self.assertEqual(args["-v"], count)


class InvalidCommandLineTests(unittest.TestCase):
    def test_unknown_option_reports_usage(self):
        usage = "Usage: report [--verbose]"
        with self.assertRaises(DocoptExit) as error:
            docopt(usage, argv=["--unknown"])
        self.assertIn(usage, str(error.exception))

    def test_ambiguous_prefix_lists_matching_options(self):
        usage = "Usage: report [--verbose] [--version]"
        with self.assertRaises(DocoptExit) as error:
            docopt(usage, argv=["--ver"])
        message = str(error.exception).splitlines()[0]
        self.assertIn("--ver is not a unique prefix", message)
        self.assertIn("--verbose", message)
        self.assertIn("--version", message)

    def test_flag_rejects_attached_value(self):
        with self.assertRaisesRegex(DocoptExit, "--verbose must not have an argument"):
            docopt("Usage: report [--verbose]", argv=["--verbose=yes"])

    def test_double_dash_cannot_supply_short_option_value(self):
        usage = """Usage: report [options] [--] <file>

Options:
  -o FILE  输出文件
"""
        with self.assertRaisesRegex(DocoptExit, "-o requires argument"):
            docopt(usage, argv=["-o", "--", "demo.txt"])

    def test_mutually_exclusive_options_cannot_be_combined(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: report [--quiet | --verbose]", argv=["--quiet", "--verbose"])

    def test_nonrepeatable_flag_cannot_be_stacked(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: report [-v]", argv=["-vv"])

    def test_unknown_command_is_rejected(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: tasks (add | remove) <task>", argv=["edit", "build"])

    def test_extra_positional_argument_is_rejected(self):
        with self.assertRaises(DocoptExit):
            docopt("Usage: report <file>", argv=["one.txt", "two.txt"])


class InvalidUsageTests(unittest.TestCase):
    def test_duplicate_usage_sections(self):
        with self.assertRaisesRegex(DocoptLanguageError, "More than one"):
            docopt("Usage: report <file>\n\nUSAGE: report --help", argv=[])

    def test_unclosed_optional_group(self):
        with self.assertRaisesRegex(DocoptLanguageError, "unmatched"):
            docopt("Usage: report [--verbose", argv=[])

    def test_conflicting_short_option_aliases(self):
        usage = """Usage: report [-v]

Options:
  -v --verbose  显示详细信息
  -v --version  显示版本
"""
        with self.assertRaisesRegex(DocoptLanguageError, "-v is specified ambiguously"):
            docopt(usage, argv=["-v"])


def run_example(filename, *argv):
    """运行示例的主程序并捕获输出，结束后恢复命令行和模块搜索路径。"""
    script = str(Path(__file__).resolve().parent / "examples_local" / filename)
    with patch.object(sys, "argv", [script, *argv]), patch.object(sys, "path", sys.path.copy()):
        with redirect_stdout(io.StringIO()) as output:
            runpy.run_path(script, run_name="__main__")
    return output.getvalue()


class ComposeExampleTests(unittest.TestCase):
    def test_default_sample_is_case_sensitive(self):
        output = run_example("ex05_compose.py")
        self.assertEqual(json.loads(output), {"Python": 2, "测试": 2, "python": 1})
        self.assertIn("测试", output)

    def test_default_top_three_keeps_first_seen_order_for_ties(self):
        output = run_example("ex05_compose.py", "c", "b", "a", "d", "d")
        self.assertEqual(list(json.loads(output).items()), [("d", 2), ("c", 1), ("b", 1)])

    def test_ignore_case_merges_words_before_limiting_results(self):
        output = run_example("ex05_compose.py", "-i", "-n", "1", "Blue", "red", "BLUE")
        self.assertEqual(json.loads(output), {"blue": 2})

    def test_explicit_words_replace_sample(self):
        output = run_example("ex05_compose.py", "--top=1", "红", "蓝", "红")
        self.assertEqual(json.loads(output), {"红": 2})

    def test_double_dash_allows_option_names_as_words(self):
        output = run_example("ex05_compose.py", "--", "--help", "-i", "-i")
        self.assertEqual(json.loads(output), {"-i": 2, "--help": 1})

    def test_invalid_top_exits_with_explanation(self):
        for value in ("0", "-1", "abc"):
            with self.subTest(value=value):
                with self.assertRaises(SystemExit) as error:
                    run_example("ex05_compose.py", "--top=" + value)
                self.assertEqual(error.exception.code, "--top 必须是正整数")


class OptionsExampleTests(unittest.TestCase):
    def setUp(self):
        self.output = run_example("ex06_options.py")

    def test_default_mode_consumes_verbose_after_command(self):
        self.assertIn(
            "options_first=False\n主程序 --verbose = True\n转发给 build ['demo.txt']",
            self.output,
        )

    def test_options_first_forwards_verbose_after_command(self):
        self.assertIn(
            "options_first=True\n主程序 --verbose = False\n转发给 build ['--verbose', 'demo.txt']",
            self.output,
        )

    def test_custom_help_allows_subsequent_help_forwarding(self):
        self.assertIn(
            "自定义帮助：请在子命令前指定主程序选项。\n"
            "主程序 --verbose = True\n转发给 build ['--help']",
            self.output,
        )


class UnicodeExampleTests(unittest.TestCase):
    def test_titles_and_tags(self):
        cases = [
            ([], "月光下的 Café ☕", ["随笔", "中文 阅读"]),
            (["收藏", "春日・京都"], "春日・京都", []),
            (
                ["收藏", "星际旅行 🚀", "--标签=科幻", "--标签=太空 探索"],
                "星际旅行 🚀",
                ["科幻", "太空 探索"],
            ),
            (
                ["收藏", "读书", "-t", "散文", "--标签", "诗歌", "-t散文"],
                "读书",
                ["散文", "诗歌", "散文"],
            ),
            (["收藏", "笔记", "--标签=主题=数学"], "笔记", ["主题=数学"]),
            # 预组合字符和分解字符看起来相同，解析后应保留原始码点。
            (["收藏", "咖啡", "-t", "é", "-t", "e\u0301"], "咖啡", ["é", "e\u0301"]),
        ]
        for argv, title, tags in cases:
            with self.subTest(argv=argv):
                output = run_example("ex07_unicode.py", *argv)
                self.assertEqual(
                    ast.literal_eval(output),
                    {"收藏": True, "<标题>": title, "--标签": tags, "--help": False},
                )

    def test_invalid_commands_and_options(self):
        cases = [
            ["收藏"],
            ["删除", "春日"],
            ["收藏", "春日", "--标签"],
            ["收藏", "春日", "--分类=散文"],
        ]
        for argv in cases:
            with self.subTest(argv=argv):
                with self.assertRaises(DocoptExit) as error:
                    run_example("ex07_unicode.py", *argv)
                self.assertIn("ex07_unicode.py 收藏 <标题>", str(error.exception))


if __name__ == "__main__":
    unittest.main()

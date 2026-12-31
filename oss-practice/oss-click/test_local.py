"""使用当前仓库的 Click 测试命令行基本用法、边界情况、错误路径和本地示例。"""

import sys
import unittest
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path[:0] = [str(SRC), str(ROOT)]

import click
from click.testing import CliRunner
from examples_local.ex05_compose import count_levels, summarize
from examples_local.ex06_options import plan
from examples_local.ex07_unicode import inspect_text

if Path(click.__file__).resolve() != SRC / "click" / "__init__.py":
    raise ImportError("测试需要使用当前仓库的 src/click。")


@click.command()
@click.argument("name")
@click.option("-n", "--count", type=click.IntRange(1, 3), default=1, help="问候次数。")
@click.option("--upper", is_flag=True)
def greet(name: str, count: int, upper: bool) -> None:
    """向 NAME 问好。"""
    message = f"Hello, {name}!"
    for _ in range(count):
        click.echo(message.upper() if upper else message)


@click.group()
@click.option("--sep", default=",")
@click.pass_context
def words(ctx: click.Context, sep: str) -> None:
    ctx.obj = sep


@words.command()
@click.argument("items", nargs=-1, required=True)
@click.pass_obj
def join(sep: str, items: tuple[str, ...]) -> None:
    click.echo(sep.join(items))


class TestClick(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def test_argument_and_defaults(self):
        result = self.runner.invoke(greet, ["世界"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "Hello, 世界!\n")
        self.assertEqual(result.stderr, "")

    def test_count_option_converts_to_integer(self):
        result = self.runner.invoke(greet, ["--count", "2", "Click"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "Hello, Click!\n" * 2)

    def test_short_option_and_flag(self):
        result = self.runner.invoke(greet, ["-n", "3", "--upper", "Click"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "HELLO, CLICK!\n" * 3)

    def test_generated_help(self):
        result = self.runner.invoke(greet, ["--help"])
        self.assertEqual(result.exit_code, 0)
        self.assertIn("向 NAME 问好。", result.stdout)
        self.assertIn("--count", result.stdout)
        self.assertIn("问候次数。", result.stdout)

    def test_required_argument(self):
        result = self.runner.invoke(greet, [])
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Missing argument 'NAME'", result.stderr)

    def test_count_out_of_range(self):
        result = self.runner.invoke(greet, ["--count", "4", "Click"])
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--count", result.stderr)
        self.assertIn("1<=x<=3", result.stderr)

    def test_group_dispatch_and_variadic_arguments(self):
        result = self.runner.invoke(words, ["join", "red", "blue", "red"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "red,blue,red\n")

    def test_group_passes_option_to_subcommand(self):
        result = self.runner.invoke(words, ["--sep", "/", "join", "a", "b"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "a/b\n")

    def test_prompt_for_missing_option(self):
        @click.command()
        @click.option("--color", type=click.Choice(["red", "blue"]), prompt="颜色")
        def choose(color):
            click.echo(f"已选 {color}")

        result = self.runner.invoke(choose, input="blue\n")
        self.assertEqual(result.exit_code, 0)
        self.assertIn("颜色", result.stdout)
        self.assertTrue(result.stdout.endswith("已选 blue\n"))

    def test_echo_separates_output_streams(self):
        @click.command()
        def report():
            click.echo("进度", err=True)
            click.echo("完成", nl=False)

        result = self.runner.invoke(report)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "完成")
        self.assertEqual(result.stderr, "进度\n")


class TestClickEdgeCases(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def test_empty_string_satisfies_required_argument(self):
        result = self.runner.invoke(greet, [""])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "Hello, !\n")

    def test_empty_separator_overrides_default(self):
        result = self.runner.invoke(words, ["--sep=", "join", "a", "b"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "ab\n")

    def test_missing_required_variadic_arguments(self):
        result = self.runner.invoke(words, ["join"])
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Missing argument 'ITEMS...'", result.stderr)

    def test_end_of_options_treats_help_as_text(self):
        result = self.runner.invoke(greet, ["--", "--help"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "Hello, --help!\n")

    def test_omitted_options_return_none_and_empty_tuple(self):
        @click.command()
        @click.option("--label")
        @click.option("--tag", multiple=True)
        def collect(label, tag):
            return label, tag

        result = self.runner.invoke(collect, [], standalone_mode=False)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.return_value, (None, ()))

    def test_echo_none_only_writes_requested_newline(self):
        output = StringIO()
        click.echo(None, file=output, nl=False)
        self.assertEqual(output.getvalue(), "")
        click.echo(None, file=output)
        self.assertEqual(output.getvalue(), "\n")

    def test_count_rejects_zero(self):
        result = self.runner.invoke(greet, ["--count", "0", "Click"])
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--count", result.stderr)
        self.assertIn("1<=x<=3", result.stderr)

    def test_int_range_rejects_extreme_values(self):
        bounded = click.IntRange(1, 3)
        for value in (-(10**100), 10**100):
            with self.subTest(value=value), self.assertRaises(click.BadParameter):
                bounded(str(value))

    def test_int_range_clamps_to_open_bounds(self):
        bounded = click.IntRange(0, 10, min_open=True, max_open=True, clamp=True)
        self.assertEqual(bounded(str(-(10**100))), 1)
        self.assertEqual(bounded(str(10**100)), 9)


class TestClickErrors(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def assert_usage_error(self, command, args, error_type, *fragments):
        """检查命令行的报错和 Python 调用者收到的异常。"""
        result = self.runner.invoke(command, args)
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("Error:", result.stderr)
        for fragment in fragments:
            self.assertIn(fragment, result.stderr)

        with self.assertRaises(error_type):
            self.runner.invoke(command, args, standalone_mode=False)

    def test_unknown_option(self):
        self.assert_usage_error(
            greet, ["--unknown", "Click"], click.NoSuchOption, "--unknown"
        )

    def test_missing_option_value(self):
        self.assert_usage_error(
            greet,
            ["Click", "--count"],
            click.BadOptionUsage,
            "--count",
            "requires a value",
        )

    def test_flag_rejects_explicit_value(self):
        self.assert_usage_error(
            greet,
            ["--upper=yes", "Click"],
            click.BadOptionUsage,
            "--upper",
            "does not take a value",
        )

    def test_non_integer_count(self):
        self.assert_usage_error(
            greet, ["--count", "abc", "Click"], click.BadParameter, "--count", "abc"
        )

    def test_extra_positional_argument(self):
        self.assert_usage_error(
            greet, ["Click", "extra"], click.BadArgumentUsage, "extra argument (extra)"
        )

    def test_unknown_subcommand(self):
        self.assert_usage_error(words, ["split"], click.NoSuchCommand, "split")

    def test_invalid_choice(self):
        @click.command()
        @click.option("--color", type=click.Choice(["red", "blue"]))
        def choose(color):
            click.echo(color)

        self.assert_usage_error(
            choose,
            ["--color", "green"],
            click.BadParameter,
            "--color",
            "green",
            "red",
            "blue",
        )

    def test_callback_rejects_blank_text(self):
        @click.command()
        @click.argument("text")
        def show(text):
            if not text.strip():
                raise click.ClickException("文本不能全为空白。")
            click.echo(text)

        result = self.runner.invoke(show, [" \t "])
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "Error: 文本不能全为空白。\n")


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def test_normalizes_levels_and_skips_blank_lines(self):
        source = StringIO('{"level":"info"}\n  \n{"level":" Info "}\n{"level":"warn"}')
        self.assertEqual(count_levels(source), {"INFO": 2, "WARN": 1})

    def test_rejects_missing_or_invalid_level(self):
        for record in ('{}', '[]', '{"level":null}', '{"level":42}', '{"level":" "}'):
            with self.subTest(record=record):
                with self.assertRaisesRegex(click.ClickException, "第 2 行的 level"):
                    count_levels(StringIO("\n" + record))

    def test_text_orders_levels_by_frequency(self):
        logs = '{"level":"error"}\n{"level":"info"}\n{"level":"info"}\n'
        result = self.runner.invoke(summarize, ["-"], input=logs)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "INFO  2\nERROR  1\n")

    def test_json_sorts_keys_and_preserves_unicode(self):
        logs = '{"level":"警告"}\n{"level":"info"}\n'
        result = self.runner.invoke(summarize, ["--format", "json", "-"], input=logs)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, '{"INFO": 1, "警告": 1}\n')
        self.assertEqual(result.stderr, "")

    def test_empty_log_in_both_formats(self):
        for fmt, expected in (("text", "没有日志记录。\n"), ("json", "{}\n")):
            with self.subTest(fmt=fmt):
                result = self.runner.invoke(summarize, ["--format", fmt, "-"], input="")
                self.assertEqual(result.exit_code, 0)
                self.assertEqual(result.stdout, expected)

    def test_bad_json_reports_line_without_partial_summary(self):
        result = self.runner.invoke(summarize, ["-"], input='{"level":"ok"}\n\n{')
        self.assertEqual(result.exit_code, 1)
        self.assertEqual(result.stdout, "")
        self.assertIn("第 3 行不是有效的 JSON", result.stderr)


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def test_default_plan_only_shows_total(self):
        result = self.runner.invoke(plan, [])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "共 2 项，合计 45 分钟。\n")

    def test_verbose_sorts_default_tasks_by_duration(self):
        result = self.runner.invoke(plan, ["-v"])
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(
            result.stdout, "练习  30 分钟\n阅读  15 分钟\n共 2 项，合计 45 分钟。\n"
        )

    def test_repeated_tasks_replace_defaults_and_show_running_total(self):
        args = ["-vv", "--sort", "--task", "复习", "1", "--task", "编程", "25"]
        result = self.runner.invoke(plan, args)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(
            result.stdout,
            "编程  25 分钟（累计 25 分钟）\n"
            "复习  1 分钟（累计 26 分钟）\n"
            "共 2 项，合计 26 分钟。\n",
        )

    def test_no_sort_accumulates_in_input_order(self):
        args = ["-v", "-v", "--no-sort", "--task", "复习", "1", "--task", "编程", "25"]
        result = self.runner.invoke(plan, args)
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(
            result.stdout,
            "复习  1 分钟（累计 1 分钟）\n"
            "编程  25 分钟（累计 26 分钟）\n"
            "共 2 项，合计 26 分钟。\n",
        )

    def test_rejects_nonpositive_minutes(self):
        for minutes in ("0", "-1"):
            with self.subTest(minutes=minutes):
                result = self.runner.invoke(plan, ["--task", "复习", minutes])
                self.assertEqual(result.exit_code, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("--task", result.stderr)
                self.assertIn("x>=1", result.stderr)

    def test_rejects_task_without_minutes(self):
        result = self.runner.invoke(plan, ["--task", "复习"])
        self.assertEqual(result.exit_code, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("--task", result.stderr)
        self.assertIn("requires 2 values", result.stderr)


class TestEx07Unicode(unittest.TestCase):
    def setUp(self):
        self.runner = CliRunner(catch_exceptions=False)

    def test_code_point_and_utf8_counts(self):
        cases = [
            ("", 0, 0),
            ("Click", 5, 5),
            ("中文", 2, 6),
            ("中文 Click 🌏", 10, 17),
            ("👩\u200d💻", 3, 11),
        ]
        for text, points, size in cases:
            with self.subTest(text=text):
                result = self.runner.invoke(inspect_text, [text])
                self.assertEqual(result.exit_code, 0, result.stderr)
                self.assertEqual(
                    result.stdout,
                    f"{text}\n{points} 个码点，UTF-8 编码占 {size} 字节\n",
                )

    def test_normalization_and_code_point_listing(self):
        cases = [
            ("原样", "e\u0301", "e\u0301", 2, 3, "U+0065 U+0301"),
            ("NFC", "e\u0301", "é", 1, 2, "U+00E9"),
            ("NFC", "Ａ，", "Ａ，", 2, 6, "U+FF21 U+FF0C"),
            ("NFKC", "Ａ，", "A,", 2, 2, "U+0041 U+002C"),
        ]
        for form, text, expected, points, size, codes in cases:
            with self.subTest(form=form, text=text):
                args = ["--形式", form, "--码点", text]
                result = self.runner.invoke(inspect_text, args)
                self.assertEqual(result.exit_code, 0, result.stderr)
                self.assertEqual(
                    result.stdout,
                    f"{expected}\n{points} 个码点，UTF-8 编码占 {size} 字节\n{codes}\n",
                )

    def test_invalid_normalization_form(self):
        for form in ("", "未知", "nfc"):
            with self.subTest(form=form):
                result = self.runner.invoke(inspect_text, ["--形式", form, "中文"])
                self.assertEqual(result.exit_code, 2)
                self.assertEqual(result.stdout, "")
                self.assertIn("--形式", result.stderr)
                self.assertIn(repr(form), result.stderr)
                self.assertIn("NFKC", result.stderr)


if __name__ == "__main__":
    unittest.main()

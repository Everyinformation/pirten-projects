"""本地 pycodestyle 的基本用法、核心 API、边界和错误路径测试。"""

import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

from examples_local import ex05_compose, ex06_options

# 只加载同目录的源码，独立于已安装的包和个人配置。
spec = spec_from_file_location(
    "pycodestyle", Path(__file__).with_name("pycodestyle.py")
)
pycodestyle = module_from_spec(spec)
spec.loader.exec_module(pycodestyle)
pycodestyle.USER_CONFIG = None


class TestChecker(unittest.TestCase):
    def test_clean_code(self):
        checker = pycodestyle.Checker(
            lines=["def double(x):\n", "    return x * 2\n"], quiet=True
        )
        self.assertEqual(checker.check_all(), 0)

    def test_diagnostic_location(self):
        checker = pycodestyle.Checker(filename="demo.py", lines=["x=1\n"])
        with redirect_stdout(StringIO()) as output:
            count = checker.check_all()
        self.assertEqual(count, 1)
        self.assertIn("demo.py:1:2: E225 ", output.getvalue())

    def test_counts_errors_and_warnings(self):
        checker = pycodestyle.Checker(lines=["x=1  \n"], quiet=True)
        self.assertEqual(checker.check_all(), 2)
        self.assertEqual(checker.report.get_count("E225"), 1)
        self.assertEqual(checker.report.get_count("W291"), 1)


class TestStyleGuide(unittest.TestCase):
    def test_select_by_prefix(self):
        guide = pycodestyle.StyleGuide(quiet=True, select=["E4"])
        lines = ["import os, sys\n", "x=1\n"]
        self.assertEqual(guide.input_file("demo.py", lines=lines), 1)
        self.assertEqual(guide.options.report.get_count("E401"), 1)

    def test_ignore_specific_code(self):
        guide = pycodestyle.StyleGuide(quiet=True, ignore=["E225"])
        self.assertEqual(guide.input_file("demo.py", lines=["x=1  \n"]), 1)
        self.assertEqual(guide.options.report.get_count("W291"), 1)

    def test_max_line_length(self):
        guide = pycodestyle.StyleGuide(quiet=True, max_line_length=8)
        self.assertEqual(guide.input_file("a.py", lines=["x = 1234\n"]), 0)
        self.assertEqual(guide.input_file("b.py", lines=["y = 12345\n"]), 1)
        self.assertEqual(guide.options.report.get_count("E501"), 1)

    def test_check_files_recurses_and_filters(self):
        guide = pycodestyle.StyleGuide(quiet=True, exclude=["generated.py"])
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pkg = root / "pkg"
            pkg.mkdir()
            (root / "app.py").write_text("x=1\n", encoding="utf-8")
            (pkg / "util.py").write_text("y = 2  \n", encoding="utf-8")
            (root / "generated.py").write_text("z=3\n", encoding="utf-8")
            (root / "notes.txt").write_text("a=4\n", encoding="utf-8")
            report = guide.check_files([directory])

        self.assertEqual(report.counters["files"], 2)
        self.assertEqual(report.total_errors, 2)
        self.assertEqual(report.get_count("E225"), 1)
        self.assertEqual(report.get_count("W291"), 1)

    def test_report_accumulates_and_resets(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        report = guide.init_report()
        guide.input_file("a.py", lines=["x=1  \n"])
        guide.input_file("b.py", lines=["y=2\n"])
        self.assertEqual(report.file_errors, 1)
        self.assertEqual(report.total_errors, 3)
        self.assertEqual(report.get_count("E"), 2)
        self.assertEqual(report.get_count("W"), 1)

        fresh = guide.init_report()
        self.assertEqual(fresh.total_errors, 0)
        self.assertEqual(fresh.get_statistics(), [])


class TestEdgeCases(unittest.TestCase):
    def test_empty_input_without_filename(self):
        for lines in (None, []):
            with self.subTest(lines=lines):
                checker = pycodestyle.Checker(lines=lines, quiet=True)
                self.assertEqual(checker.check_all(), 0)
                self.assertEqual(checker.report.counters["physical lines"], 0)

    def test_none_reads_file_but_empty_list_overrides_it(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "demo.py"
            path.write_text("x=1\n", encoding="utf-8")
            guide = pycodestyle.StyleGuide(quiet=True)
            self.assertEqual(guide.input_file(str(path), lines=None), 1)
            self.assertEqual(guide.options.report.get_count("E225"), 1)
            self.assertEqual(guide.input_file(str(path), lines=[]), 0)

    def test_single_blank_line(self):
        checker = pycodestyle.Checker(lines=["\n"], quiet=True)
        self.assertEqual(checker.check_all(), 1)
        self.assertEqual(checker.report.get_count("W391"), 1)

    def test_unicode_without_final_newline(self):
        checker = pycodestyle.Checker(
            filename="demo.py", lines=['问候 = "你好"']
        )
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(checker.check_all(), 1)
        self.assertIn("demo.py:1:10: W292 ", output.getvalue())

    def test_unclosed_parenthesis(self):
        checker = pycodestyle.Checker(lines=["total = (1 + 2\n"], quiet=True)
        self.assertEqual(checker.check_all(), 1)
        self.assertEqual(checker.report.get_count("E901"), 1)

    def test_very_long_line(self):
        line = 'message = "' + 'x' * 10_000 + '"\n'
        checker = pycodestyle.Checker(lines=[line], quiet=True)
        self.assertEqual(checker.check_all(), 1)
        self.assertEqual(checker.report.get_count("E501"), 1)

    def test_none_disables_doc_length_limit(self):
        for limit, expected in ((None, 0), (8, 1)):
            with self.subTest(limit=limit):
                checker = pycodestyle.Checker(
                    lines=["# A long comment.\n"], max_doc_length=limit,
                    quiet=True,
                )
                self.assertEqual(checker.check_all(), expected)
                self.assertEqual(checker.report.get_count("W505"), expected)

    def test_empty_path_list(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        report = guide.check_files([])
        self.assertEqual(report.counters["files"], 0)
        self.assertEqual(report.total_errors, 0)
        self.assertEqual(report.get_statistics(), [])


class TestErrorPaths(unittest.TestCase):
    def test_missing_file_does_not_stop_batch(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        with TemporaryDirectory() as directory:
            missing = Path(directory) / "missing.py"
            existing = Path(directory) / "demo.py"
            existing.write_text("x=1\n", encoding="utf-8")
            report = guide.check_files([str(missing), str(existing)])

        self.assertEqual(report.total_errors, 2)
        self.assertEqual(report.get_count("E902"), 1)
        self.assertEqual(report.get_count("E225"), 1)

    def test_directory_passed_as_file_reports_e902(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        with TemporaryDirectory() as directory:
            self.assertEqual(guide.input_file(directory), 1)
        self.assertEqual(guide.options.report.get_count("E902"), 1)

    def test_unterminated_multiline_string_reports_e901(self):
        checker = pycodestyle.Checker(lines=['msg = """oops\n'], quiet=True)
        self.assertEqual(checker.check_all(), 1)
        self.assertEqual(checker.report.get_count("E901"), 1)

    def test_bytes_instead_of_text_raises_type_error(self):
        with self.assertRaises(TypeError):
            pycodestyle.Checker(lines=[b"x = 1\n"], quiet=True)

    def test_non_integer_line_length_in_config(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "style.ini"
            config.write_text(
                "[pycodestyle]\nmax-line-length = abc\n", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                pycodestyle.process_options(config_file=str(config))

    def test_invalid_cli_options_exit_with_status_two(self):
        options = ["--unknown-flag", "--max-line-length=abc", "--indent-size"]
        for option in options:
            with self.subTest(option=option):
                with redirect_stderr(StringIO()) as stderr:
                    with self.assertRaises(SystemExit) as caught:
                        pycodestyle.process_options([option])
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(option.split("=")[0], stderr.getvalue())


class TestEx05Compose(unittest.TestCase):
    def test_demo_json_report(self):
        # 隔离示例入口对导入路径和模块缓存的修改。
        with (
            patch.object(sys, "path", sys.path.copy()),
            patch.dict(sys.modules, pycodestyle=pycodestyle),
            redirect_stdout(StringIO()) as output,
        ):
            ex05_compose.main()

        summary = json.loads(output.getvalue())
        self.assertEqual(summary["by_file"], {
            "shop/__init__.py": 0,
            "shop/cart.py": 2,
            "shop/rates.py": 1,
        })
        self.assertEqual(summary["by_code"], {"E225": 2, "W291": 1})
        self.assertEqual(summary["total"], 3)

    def test_utf8_source_and_final_newlines(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        with BytesIO() as buffer:
            with ZipFile(buffer, "w") as archive:
                archive.writestr("ok.py", '问候 = "你好"\n')
                archive.writestr("other.py", '问候 = "你好"')
                archive.writestr("notes.txt", "x=1\n")
            summary = ex05_compose.check_archive(buffer, guide)

        self.assertEqual(summary["by_file"], {"ok.py": 0, "other.py": 1})
        self.assertEqual(summary["by_code"], {"W292": 1})
        self.assertEqual(summary["total"], 1)

    def test_empty_archive_resets_previous_counts(self):
        guide = pycodestyle.StyleGuide(quiet=True)
        with ex05_compose.demo_archive() as buffer:
            first = ex05_compose.check_archive(buffer, guide)
        self.assertEqual(first["total"], 3)

        with BytesIO() as empty:
            with ZipFile(empty, "w"):
                pass
            second = ex05_compose.check_archive(empty, guide)
        self.assertEqual(second, {"by_file": {}, "by_code": {}, "total": 0})


class TestEx06Options(unittest.TestCase):
    def run_check(self, *, line_offset=0, **options):
        guide = pycodestyle.StyleGuide(**options)
        with redirect_stdout(StringIO()) as output:
            ex06_options.check(guide, line_offset=line_offset)
        return output.getvalue().splitlines()

    def test_default_options(self):
        self.assertEqual(self.run_check(), ["问题总数：0"])

    def test_hang_closing(self):
        diagnostic, total = self.run_check(hang_closing=True)
        self.assertTrue(diagnostic.startswith("orders.py:5:1: E133 "))
        self.assertEqual(total, "问题总数：1")

    def test_max_doc_length(self):
        diagnostic, total = self.run_check(max_doc_length=24)
        self.assertTrue(diagnostic.startswith("orders.py:1:25: W505 "))
        self.assertEqual(total, "问题总数：1")

    def test_combined_options_with_line_offset(self):
        comment, bracket, total = self.run_check(
            hang_closing=True, max_doc_length=24, line_offset=40,
        )
        self.assertTrue(comment.startswith("orders.py:41:25: W505 "))
        self.assertTrue(bracket.startswith("orders.py:45:1: E133 "))
        self.assertEqual(total, "问题总数：2")


class TestUnicodeDiagnostics(unittest.TestCase):
    def assert_diagnostics(self, source, expected, **options):
        guide = pycodestyle.StyleGuide(
            format="%(code)s:%(row)d:%(col)d", **options
        )
        with redirect_stdout(StringIO()) as output:
            count = guide.input_file("demo.py", lines=source.splitlines(True))
        self.assertEqual(count, len(expected))
        self.assertEqual(output.getvalue().splitlines(), expected)

    def test_line_length_in_code_points(self):
        cases = [
            ('问候 = "你"\n', 9, []),
            ('问候 = "你好"\n', 9, []),
            ('问候 = "你好！"\n', 9, ["E501:1:10"]),
            ('问候 = "你🙂"\r\n', 9, []),
            # 预组字符 é 占一个码点，e 加组合重音符占两个码点。
            ('问候 = "é"\n', 8, []),
            ('问候 = "e\u0301"\n', 8, ["E501:1:9"]),
        ]
        for source, limit, expected in cases:
            with self.subTest(source=source, limit=limit):
                self.assert_diagnostics(
                    source, expected, max_line_length=limit,
                )

    def test_diagnostic_columns(self):
        cases = [
            ("数量 = 12\n", []),
            ("x=12\n", ["E225:1:2"]),
            ("数量=12\n", ["E225:1:3"]),
            ('标记 = "🍎"  \n', ["W291:1:9"]),
            ("价格 = [\n    2  + 3,\n]\n", ["E221:2:6"]),
            ('问候 = "你好"\n数量=12  \n', ["E225:2:3", "W291:2:6"]),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assert_diagnostics(source, expected)


if __name__ == "__main__":
    unittest.main()

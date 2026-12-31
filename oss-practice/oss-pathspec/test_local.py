"""用 unittest 验证当前项目中 pathspec 的基本用法和核心 API。"""

import sys
import unittest
from ast import literal_eval
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import normalize
from unittest.mock import patch
from zipfile import ZipFile

import pathspec
from pathspec import GitIgnoreSpec, PathSpec, lookup_pattern
from pathspec.patterns.gitignore import GitIgnorePatternError
from pathspec.patterns.gitignore.spec import GitIgnoreSpecPattern
from pathspec.util import CheckResult, iter_tree_entries

LOCAL_PACKAGE = Path(__file__).resolve().parent / "pathspec" / "__init__.py"
if Path(pathspec.__file__).resolve() != LOCAL_PACKAGE:
    raise ImportError("请从项目根目录运行测试，确保导入本地 pathspec 包。")

# 示例脚本会调整导入路径，只让它们修改临时副本。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class TestPathSpec(unittest.TestCase):
    def test_from_lines_reads_text_stream(self):
        rules = StringIO("# Python files\n\n*.py\n")
        spec = PathSpec.from_lines("gitignore", rules)
        self.assertTrue(spec.match_file("main.py"))
        self.assertFalse(spec.match_file("# Python files"))

    def test_construct_from_compiled_patterns(self):
        factory = lookup_pattern("gitignore")
        spec = PathSpec([factory("*.py"), factory("!test_*.py")])
        self.assertEqual(len(spec), 2)
        self.assertEqual(spec, PathSpec.from_lines("gitignore", ["*.py", "!test_*.py"]))

    def test_match_file_recursive_glob(self):
        spec = PathSpec.from_lines("gitignore", ["src/**/*.py"])
        self.assertTrue(spec.match_file("src/main.py"))
        self.assertTrue(spec.match_file("src/pkg/utils.py"))
        self.assertFalse(spec.match_file("src/pkg/README.md"))
        self.assertFalse(spec.match_file("tests/main.py"))

    def test_last_matching_rule_wins(self):
        spec = PathSpec.from_lines("gitignore", ["*.py", "!test_*.py", "test_core.py"])
        self.assertFalse(spec.match_file("tests/test_utils.py"))
        self.assertTrue(spec.match_file("tests/test_core.py"))

    def test_match_files_preserves_paths_and_order(self):
        spec = PathSpec.from_lines("gitignore", ["*.py"])
        files = [Path("src/z.py"), Path("README.md"), Path("a.py")]
        self.assertEqual(list(spec.match_files(files)), [files[0], files[2]])

    def test_custom_separator(self):
        spec = PathSpec.from_lines("gitignore", ["src/*.py"])
        self.assertTrue(spec.match_file(r"src\main.py", separators=["\\"]))


class TestGitIgnoreSpec(unittest.TestCase):
    def setUp(self):
        self.spec = GitIgnoreSpec.from_lines(["*.log", "!keep.log", "build/"])

    def test_negate_keeps_exceptions_and_unmatched_files(self):
        files = ["app.log", "keep.log", "build/app.zip", "main.py"]
        kept = self.spec.match_files(files, negate=True)
        self.assertEqual(list(kept), ["keep.log", "main.py"])

    def test_directory_marker(self):
        self.assertFalse(self.spec.match_file("build"))
        self.assertTrue(self.spec.match_file("build/"))
        self.assertTrue(self.spec.match_file("build/app.zip"))

    def test_check_file_reports_ignored_parent(self):
        spec = GitIgnoreSpec.from_lines(["build/", "!build/keep.txt"])
        result = spec.check_file("build/keep.txt")
        self.assertEqual(result, CheckResult("build/keep.txt", True, 0))

    def test_check_files_distinguishes_three_outcomes(self):
        results = self.spec.check_files(["app.log", "keep.log", "main.py"])
        self.assertEqual(list(results), [
            CheckResult("app.log", True, 0),
            CheckResult("keep.log", False, 1),
            CheckResult("main.py", None, None),
        ])


class TestEdgeCases(unittest.TestCase):
    def test_empty_rules(self):
        spec = GitIgnoreSpec.from_lines([])
        files = ["main.py", "build/app.zip"]
        self.assertEqual(spec.check_file("main.py"), CheckResult("main.py", None, None))
        self.assertEqual(list(spec.match_files(files)), [])
        self.assertEqual(list(spec.match_files(files, negate=True)), files)

    def test_blank_lines_and_comments_have_no_effect(self):
        spec = PathSpec.from_lines("gitignore", ["", "\n", "   ", "# note"])
        self.assertFalse(spec.match_file("# note"))
        self.assertFalse(spec.match_file("main.py"))

    def test_empty_file_list(self):
        spec = PathSpec.from_lines("gitignore", ["*"])
        self.assertEqual(list(spec.match_files([])), [])
        self.assertEqual(list(spec.match_files([], negate=True)), [])
        self.assertEqual(list(spec.check_files([])), [])

    def test_wildcard_does_not_match_empty_path(self):
        spec = GitIgnoreSpec.from_lines(["*"])
        for path in ("", "./", "/"):
            with self.subTest(path=path):
                self.assertEqual(spec.check_file(path), CheckResult(path, None, None))

    def test_none_instead_of_rule_list(self):
        with self.assertRaises(TypeError):
            PathSpec.from_lines("gitignore", None)
        with self.assertRaises(TypeError):
            GitIgnoreSpec.from_lines(None)

    def test_none_instead_of_path(self):
        spec = GitIgnoreSpec.from_lines(["*"])
        with self.assertRaises(TypeError):
            spec.match_file(None)

    def test_invalid_file_collections(self):
        spec = PathSpec.from_lines("gitignore", ["*.py"])
        for files in (None, "main.py"):
            with self.subTest(files=files):
                # 批量方法在迭代时才检查输入。
                with self.assertRaises(TypeError):
                    list(spec.match_files(files))
                with self.assertRaises(TypeError):
                    list(spec.check_files(files))

    def test_escape_special_characters_in_unicode_name(self):
        name = "#报告[1].txt"
        spec = GitIgnoreSpec.from_lines([GitIgnoreSpecPattern.escape(name)])
        self.assertTrue(spec.match_file(name))
        self.assertFalse(spec.match_file("#报告1.txt"))

    def test_unclosed_bracket_default_and_strict_modes(self):
        invalid = "report[.txt"
        spec = GitIgnoreSpec.from_lines([invalid])
        self.assertFalse(spec.match_file(invalid))
        with self.assertRaises(GitIgnorePatternError):
            GitIgnoreSpecPattern(invalid, errors="raise")

    def test_very_long_filename(self):
        # 仅匹配内存中的字符串，不受文件系统对文件名长度的限制。
        spec = PathSpec.from_lines("gitignore", ["*.txt"])
        stem = "a" * 10_000
        self.assertTrue(spec.match_file(stem + ".txt"))
        self.assertFalse(spec.match_file(stem + ".txt.bak"))

    def test_deeply_nested_path(self):
        spec = PathSpec.from_lines("gitignore", ["src/**/main.py"])
        prefix = "src/" + "pkg/" * 1_000
        self.assertTrue(spec.match_file(prefix + "main.py"))
        self.assertFalse(spec.match_file(prefix + "other.py"))


class TestInvalidInputs(unittest.TestCase):
    def test_unknown_pattern_name(self):
        with self.assertRaises(KeyError) as caught:
            PathSpec.from_lines("unknown-pattern", ["*.py"])
        self.assertEqual(caught.exception.args, ("unknown-pattern",))

    def test_non_callable_pattern_factory(self):
        with self.assertRaises(TypeError):
            PathSpec.from_lines(42, ["*.py"])

    def test_bare_string_instead_of_rule_list(self):
        for rules in ("*.py", b"*.py"):
            with self.subTest(rules=rules):
                with self.assertRaises(TypeError):
                    PathSpec.from_lines("gitignore", rules)

    def test_invalid_rule_in_list(self):
        with self.assertRaises(TypeError):
            GitIgnoreSpec.from_lines(["*.py", 42])

    def test_unknown_backend(self):
        with self.assertRaises(ValueError):
            PathSpec.from_lines("gitignore", ["*.py"], backend="unknown-backend")

    def test_unknown_pattern_error_mode(self):
        with self.assertRaises(ValueError):
            GitIgnoreSpecPattern("*.py", errors="unknown-mode")

    def test_trailing_escape_in_rule(self):
        # 基础模式报错，GitIgnoreSpec 忽略无效规则并继续处理下一条。
        rules = ["broken\\", "*.py"]
        with self.assertRaises(GitIgnorePatternError):
            PathSpec.from_lines("gitignore", rules)
        spec = GitIgnoreSpec.from_lines(rules)
        self.assertEqual(list(spec.match_files(["broken", "main.py"])), ["main.py"])

    def test_invalid_path_during_iteration(self):
        spec = PathSpec.from_lines("gitignore", ["*.py"])
        matches = spec.match_files(["main.py", 42])
        self.assertEqual(next(matches), "main.py")
        with self.assertRaises(TypeError):
            next(matches)


class TestDirectoryTree(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        for name in ["main.py", "build/app.zip", "logs/debug.log"]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        self.spec = GitIgnoreSpec.from_lines(["build/", "*.log"])

    def test_match_tree_files_returns_relative_paths(self):
        matches = self.spec.match_tree_files(self.root)
        expected = [Path("build/app.zip"), Path("logs/debug.log")]
        self.assertCountEqual(map(Path, matches), expected)

    def test_check_tree_files_reports_every_file(self):
        results = self.spec.check_tree_files(self.root)
        self.assertCountEqual(results, [
            CheckResult("main.py", None, None),
            CheckResult(str(Path("build/app.zip")), True, 0),
            CheckResult(str(Path("logs/debug.log")), True, 1),
        ])

    def test_match_tree_entries_includes_directories(self):
        entries = self.spec.match_tree_entries(self.root)
        self.assertCountEqual([(Path(e.path), e.is_dir()) for e in entries], [
            (Path("build"), True),
            (Path("build/app.zip"), False),
            (Path("logs/debug.log"), False),
        ])

    def test_match_entries_negate(self):
        entries = iter_tree_entries(self.root)
        kept = self.spec.match_entries(entries, negate=True)
        self.assertCountEqual([entry.path for entry in kept], ["main.py", "logs"])

    def test_missing_root_returns_no_results_by_default(self):
        missing = self.root / "missing"
        self.assertEqual(list(self.spec.check_tree_files(missing)), [])

    def test_missing_root_reports_error_to_callback(self):
        missing = self.root / "missing"
        errors = []
        results = self.spec.check_tree_files(missing, on_error=errors.append)
        self.assertEqual(list(results), [])
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], FileNotFoundError)
        self.assertEqual(Path(errors[0].filename), missing)

    def test_non_callable_error_handler(self):
        with self.assertRaises(TypeError):
            list(self.spec.match_tree_entries(self.root, on_error="ignore"))


class TestEx05Compose(unittest.TestCase):
    def test_zip_contains_only_published_markdown_in_sorted_order(self):
        files = {
            "docs/index.md": "首页",
            "docs/guide/start.md": "入门",
            "docs/drafts/v2/plan.md": "草稿",
            "docs/style.css": "body {}",
            "README.md": "项目说明",
        }
        with ZipFile(BytesIO(ex05_compose.build_docs_zip(files))) as archive:
            expected = ["docs/guide/start.md", "docs/index.md"]
            self.assertEqual(archive.namelist(), expected)

    def test_zip_preserves_unicode_names_and_contents(self):
        files = {"docs/指南.md": "# 指南\n第一行\n第二行\n", "docs/empty.md": ""}
        with ZipFile(BytesIO(ex05_compose.build_docs_zip(files))) as archive:
            for name, content in files.items():
                with self.subTest(name=name):
                    self.assertEqual(archive.read(name).decode("utf-8"), content)

    def test_no_matches_produce_valid_empty_zip(self):
        for files in ({}, {"docs/drafts/plan.md": "草稿", "docs/logo.svg": "<svg/>"}):
            with self.subTest(files=files):
                with ZipFile(BytesIO(ex05_compose.build_docs_zip(files))) as archive:
                    self.assertEqual(archive.namelist(), [])


class TestEx06Options(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # 示例通过 main() 打印各选项的结果，按选项取值检查实际输出。
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        lines = output.getvalue().splitlines()
        cls.results = dict(line.split(" -> ", 1) for line in lines)

    def test_empty_separators_disable_replacement(self):
        matches = literal_eval(self.results["separators=()"])
        self.assertEqual(matches, ["src/main.py"])

    def test_backslash_separator_preserves_original_path(self):
        matches = literal_eval(self.results[r"separators=('\\',)"])
        self.assertEqual(matches, ["src/main.py", r"src\pkg\utils.py"])

    def test_legacy_treats_unclosed_bracket_as_literal(self):
        matches = literal_eval(self.results["errors='legacy'"])
        self.assertEqual(matches, ["draft[.txt", "README.md"])

    def test_null_skips_only_invalid_rule(self):
        matches = literal_eval(self.results["errors='null'"])
        self.assertEqual(matches, ["README.md"])

    def test_raise_reports_invalid_rule(self):
        error = self.results["errors='raise'"]
        self.assertIn("GitIgnorePatternError", error)
        self.assertIn("draft[.txt", error)


class TestUnicodePaths(unittest.TestCase):
    def test_question_mark_matches_one_code_point(self):
        spec = PathSpec.from_lines("gitignore", ["笔记/?.md"], backend="simple")
        cases = [
            ("春", True),
            ("春天", False),
            ("🌸", True),
            ("👍🏽", False),
            ("\u00e9", True),
            ("e\u0301", False),
        ]
        for stem, expected in cases:
            with self.subTest(stem=stem, code_points=len(stem)):
                self.assertEqual(spec.match_file(f"笔记/{stem}.md"), expected)

    def test_literal_match_depends_on_unicode_normalization(self):
        name = "资料/café.txt"
        cases = [
            ("NFC", "NFC", True),
            ("NFC", "NFD", False),
            ("NFD", "NFC", False),
            ("NFD", "NFD", True),
        ]
        for rule_form, path_form, expected in cases:
            with self.subTest(rule_form=rule_form, path_form=path_form):
                rule = normalize(rule_form, name)
                path = normalize(path_form, name)
                spec = PathSpec.from_lines("gitignore", [rule], backend="simple")
                self.assertEqual(spec.match_file(path), expected)

    def test_star_and_globstar_across_directories(self):
        cases = [
            ("文档/*.md", "文档/首页.md", True),
            ("文档/*.md", "文档/指南/安装.md", False),
            ("文档/**/*.md", "文档/首页.md", True),
            ("文档/**/*.md", "文档/指南/进阶/配置.md", True),
            ("文档/**/*.md", "文档/指南/安装.txt", False),
            ("文档/**/*.md", "归档/文档/首页.md", False),
        ]
        for rule, path, expected in cases:
            with self.subTest(rule=rule, path=path):
                spec = PathSpec.from_lines("gitignore", [rule], backend="simple")
                self.assertEqual(spec.match_file(path), expected)


if __name__ == "__main__":
    unittest.main()

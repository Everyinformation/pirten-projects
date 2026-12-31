"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import csv
import re
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from slugify import GERMAN, add_uppercase_char, slugify, smart_truncate

# 示例会调整导入路径，避免影响其他测试。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local.ex05_compose import add_slug_column


class SlugifyTests(unittest.TestCase):
    def test_basic_title(self):
        self.assertEqual(slugify("  Hello,   World!  "), "hello-world")

    def test_custom_separator_and_case(self):
        result = slugify("Python 3 Tips", separator="_", lowercase=False)
        self.assertEqual(result, "Python_3_Tips")

    def test_unicode_title(self):
        self.assertEqual(slugify("Python 入门", allow_unicode=True), "python-入门")

    def test_unicode_title_cases(self):
        cases = [
            ("你好，世界！", "你好-世界"),
            ("Python入门指南", "python入门指南"),
            ("Python 入门 指南", "python-入门-指南"),
            ("Ｐｙｔｈｏｎ ３：入门", "python-3-入门"),
            ("中文\u200b标题", "中文-标题"),
            ("读书📚笔记", "读书-笔记"),
        ]
        for title, expected in cases:
            with self.subTest(title=title):
                self.assertEqual(slugify(title, allow_unicode=True), expected)

    def test_html_references(self):
        self.assertEqual(slugify("A&amp;B &#67;&#x44;"), "a-b-cd")

    def test_stopwords_match_whole_words(self):
        result = slugify("The Theme of Python", stopwords=["THE", "of"])
        self.assertEqual(result, "theme-python")

    def test_custom_filter_keeps_underscores(self):
        result = slugify("Part_1: Intro", regex_pattern=r"[^a-z0-9_]+")
        self.assertEqual(result, "part_1-intro")

    def test_german_replacements_before_normalization(self):
        result = slugify("ÜBER", replacements=GERMAN, replacement_stage="pre")
        self.assertEqual(result, "ueber")

    def test_length_includes_separator(self):
        self.assertEqual(slugify("One Two", max_length=6, separator="--"), "one--t")

    def test_word_boundary_and_save_order(self):
        title = "Python Programming Tips"
        self.assertEqual(slugify(title, max_length=11, word_boundary=True), "python-tips")
        result = slugify(title, max_length=11, word_boundary=True, save_order=True)
        self.assertEqual(result, "python")


class SlugifyEdgeTests(unittest.TestCase):
    def test_empty_or_fully_filtered_input(self):
        for text in ("", " \t\n", "!@#$%", b"", bytearray()):
            with self.subTest(text=text):
                self.assertEqual(slugify(text), "")

    def test_none_is_rejected(self):
        with self.assertRaises(TypeError):
            slugify(None)

    def test_invalid_utf8_bytes_are_ignored(self):
        self.assertEqual(slugify(b"ab\xffcd"), "abcd")

    def test_all_words_removed(self):
        self.assertEqual(slugify("The End", stopwords=["the", "end"]), "")

    def test_nonpositive_length_is_unlimited(self):
        for limit in (0, -1, -(10**100)):
            with self.subTest(limit=limit):
                self.assertEqual(slugify("One Two", max_length=limit), "one-two")

    def test_huge_length_keeps_full_slug(self):
        self.assertEqual(slugify("One Two", max_length=10**100), "one-two")

    def test_invalid_length_types_are_rejected(self):
        for limit in (True, 1.5, None):
            with self.subTest(limit=limit), self.assertRaises(TypeError):
                slugify("One Two", max_length=limit)

    def test_long_word_falls_back_to_hard_cut(self):
        result = slugify("A" * 10_000, max_length=1, word_boundary=True)
        self.assertEqual(result, "a")

    def test_tiny_limit_preserves_combining_marks(self):
        # 印地语音节由一个辅音和一个元音符号组成，不能只留下辅音。
        self.assertEqual(slugify("कि", allow_unicode=True, max_length=1), "")
        self.assertEqual(slugify("कि", allow_unicode=True, max_length=2), "कि")

    def test_empty_separator_joins_words(self):
        self.assertEqual(slugify("One Two", separator=""), "onetwo")

    def test_truncation_never_emits_partial_separator(self):
        self.assertEqual(slugify("One Two", separator="--", max_length=4), "one")


class SlugifyErrorTests(unittest.TestCase):
    def test_unsupported_text_types(self):
        for text in (123, ["One", "Two"]):
            with self.subTest(text=text), self.assertRaisesRegex(TypeError, "text must be"):
                slugify(text)

    def test_non_string_separator(self):
        with self.assertRaisesRegex(TypeError, "separator"):
            slugify("One Two", separator=b"-")

    def test_unknown_keyword(self):
        with self.assertRaisesRegex(TypeError, "max_lenght"):
            slugify("One Two", max_lenght=3)

    def test_invalid_backend_even_in_unicode_mode(self):
        with self.assertRaisesRegex(ValueError, "backend"):
            slugify("入门", allow_unicode=True, backend="unknown")

    def test_invalid_replacement_stage(self):
        with self.assertRaisesRegex(ValueError, "replacement_stage"):
            slugify("One", replacement_stage="middle")

    def test_replacement_rule_requires_two_items(self):
        for rule in (("a",), ("a", "b", "c")):
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                slugify("abc", replacements=[rule])

    def test_non_string_replacement(self):
        with self.assertRaises(TypeError):
            slugify("abc", replacements=[("a", 1)])

    def test_invalid_regular_expression(self):
        with self.assertRaises(re.error):
            slugify("One Two", regex_pattern="[")

    def test_invalid_reference_does_not_block_valid_reference(self):
        # 超出 Unicode 范围的引用按普通文本过滤，后面的有效引用仍会解码。
        self.assertEqual(slugify("&#x110000; &#65;"), "x110000-a")


class HelperTests(unittest.TestCase):
    def test_smart_truncate_strips_spaces(self):
        self.assertEqual(smart_truncate("  Hello World  "), "Hello World")

    def test_smart_truncate_keeps_whole_words(self):
        result = smart_truncate("One Two Three", max_length=9, word_boundary=True)
        self.assertEqual(result, "One Two")

    def test_smart_truncate_negative_length_uses_slicing(self):
        self.assertEqual(smart_truncate("Hello", max_length=-1), "Hell")

    def test_smart_truncate_empty_separator(self):
        self.assertEqual(smart_truncate("Hello", max_length=2, separator=""), "He")
        with self.assertRaises(ValueError):
            smart_truncate("Hello", max_length=2, separator="", word_boundary=True)

    def test_add_uppercase_char_updates_original_list(self):
        rules = [("ü", "ue")]
        self.assertIs(add_uppercase_char(rules), rules)
        self.assertEqual(rules, [("Ü", "Ue"), ("ü", "ue")])

    def test_invalid_rule_leaves_original_list_unchanged(self):
        rules = [("ü", "ue"), ("a",)]
        original = rules.copy()
        with self.assertRaises(ValueError):
            add_uppercase_char(rules)
        self.assertEqual(rules, original)


class ComposeExampleTests(unittest.TestCase):
    def test_csv_preserves_columns_and_row_order(self):
        source = 'id,title\n03,"Hello, World!"\n01,Python 入门\n02,CSV & JSON\n'
        rows = list(csv.reader(StringIO(add_slug_column(source))))
        self.assertEqual(rows, [
            ["id", "title", "slug"],
            ["03", "Hello, World!", "hello-world"],
            ["01", "Python 入门", "python-入门"],
            ["02", "CSV & JSON", "csv-json"],
        ])

    def test_csv_quoted_title_with_line_break(self):
        source = 'id,title\n1,"Say ""Hello""\nAgain"\n'
        rows = list(csv.DictReader(StringIO(add_slug_column(source))))
        self.assertEqual(rows, [
            {"id": "1", "title": 'Say "Hello"\nAgain', "slug": "say-hello-again"},
        ])

    def test_csv_empty_title_preserves_row(self):
        self.assertEqual(add_slug_column("id,title\n1,\n"), "id,title,slug\n1,,\n")

    def test_csv_header_only(self):
        self.assertEqual(add_slug_column("id,title\n"), "id,title,slug\n")


class OptionsExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # ex06 的逻辑在主程序中，直接运行示例并按选项名读取结果。
        output = StringIO()
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
            runpy.run_module("examples_local.ex06_options", run_name="__main__")
        cls.results = dict(line.split(" -> ", 1) for line in output.getvalue().splitlines())

    def test_replacement_stages(self):
        self.assertEqual(self.results["replacement_stage=pre"], "r-and-d-api")
        self.assertEqual(self.results["replacement_stage=post"], "r-d-API")
        self.assertEqual(self.results["replacement_stage=both"], "r-and-d-API")

    def test_independent_decoding_options(self):
        self.assertEqual(self.results["默认解码"], "a-b-c")
        self.assertEqual(self.results["entities=False"], "a-amp-b-c")
        self.assertEqual(self.results["decimal=False"], "a-66-c")
        self.assertEqual(self.results["hexadecimal=False"], "a-b-x43")

    def test_custom_filter_keeps_underscore_and_version_dot(self):
        self.assertEqual(self.results["默认过滤"], "release-notes-v2-1")
        self.assertEqual(self.results["自定义过滤"], "release_notes-v2.1")


if __name__ == "__main__":
    unittest.main()

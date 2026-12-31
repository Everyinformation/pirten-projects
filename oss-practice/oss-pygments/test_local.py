"""在项目根目录运行 python3 -B -E -S -m unittest -v test_local。"""

import json
import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

import pygments
from pygments import highlight, lex
from pygments.filters import ErrorToken, find_filter_class
from pygments.formatters import (
    HtmlFormatter, get_formatter_by_name, get_formatter_for_filename,
)
from pygments.lexers import (
    PythonLexer, TextLexer, find_lexer_class_for_filename, get_lexer_by_name,
    get_lexer_for_filename, get_lexer_for_mimetype, guess_lexer,
)
from pygments.styles import get_style_by_name
from pygments.token import Error, Keyword, Name, Number, Whitespace
from pygments.util import ClassNotFound, OptionError

# 示例会将项目目录插入 sys.path，测试结束后不应留下重复路径。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local.ex05_compose import count_keywords


def setUpModule():
    package = Path(__file__).resolve().parent / "pygments"
    if Path(pygments.__file__).resolve() != package / "__init__.py":
        raise ImportError("测试需要使用项目目录中的 pygments 包")


class HighlightTests(unittest.TestCase):
    def test_python_to_html(self):
        html = highlight("print(42)\n", PythonLexer(), HtmlFormatter())
        self.assertIn('<div class="highlight">', html)
        self.assertIn('<span class="nb">print</span>', html)
        self.assertIn('<span class="mi">42</span>', html)

    def test_lex_preserves_code_and_identifies_tokens(self):
        code = "def answer():\n    return 42\n"
        tokens = list(lex(code, PythonLexer()))
        self.assertEqual("".join(value for _, value in tokens), code)
        self.assertIn((Keyword, "def"), tokens)
        self.assertIn((Name.Function, "answer"), tokens)
        self.assertIn((Number.Integer, "42"), tokens)

    def test_format_after_lex_matches_highlight(self):
        code = "x = 3\n"
        tokens = list(lex(code, PythonLexer()))
        formatter = HtmlFormatter(nowrap=True)
        self.assertEqual(pygments.format(tokens, formatter),
                         highlight(code, PythonLexer(), formatter))
        self.assertEqual(pygments.format(tokens, get_formatter_by_name("text")), code)

    def test_empty_input_and_ensurenl(self):
        self.assertEqual(list(lex("", PythonLexer())), [(Whitespace, "\n")])
        self.assertEqual(list(lex("", PythonLexer(ensurenl=False))), [])

    def test_html_escaping_without_wrapper(self):
        html = highlight("中文 <tag> &\n", TextLexer(), HtmlFormatter(nowrap=True))
        self.assertEqual(html, "中文 &lt;tag&gt; &amp;\n")

    def test_utf8_output(self):
        formatter = get_formatter_by_name("text", encoding="utf-8")
        self.assertEqual(highlight("中文\n", TextLexer(), formatter), "中文\n".encode())

    def test_output_stream(self):
        out = StringIO()
        result = highlight("x = 3\n", PythonLexer(), get_formatter_by_name("text"),
                           outfile=out)
        self.assertIsNone(result)
        self.assertEqual(out.getvalue(), "x = 3\n")

    def test_linked_line_numbers(self):
        formatter = HtmlFormatter(linenos="inline", lineanchors="L", anchorlinenos=True)
        html = highlight("x = 1\ny = 2\n", PythonLexer(), formatter)
        for number in (1, 2):
            self.assertIn(f'id="L-{number}"', html)
            self.assertIn(f'href="#L-{number}"', html)


class ParameterizedLexerTests(unittest.TestCase):
    # 每行给出语言别名、源码和一个应识别出的代表性 token。
    cases = (
        ("python", 'def 提示():\n    return "💡 建议"\n', (Name.Function, "提示")),
        ("javascript", 'const label = "中文 & 💡";\n', (Keyword.Declaration, "const")),
        ("sql", "SELECT '中文' AS label;\n", (Keyword, "SELECT")),
        ("json", '{"标题": "你好 <世界>"}\n', (Name.Tag, '"标题"')),
        ("html", "<p>欢迎 💡</p>\n", (Name.Tag, "p")),
    )

    def test_language_specific_tokens(self):
        for alias, code, expected in self.cases:
            with self.subTest(language=alias):
                tokens = list(lex(code, get_lexer_by_name(alias)))
                self.assertIn(expected, tokens)
                self.assertEqual([value for kind, value in tokens if kind in Error], [])
                self.assertEqual("".join(value for _, value in tokens), code)

    def test_encoded_input_matches_unicode_tokens(self):
        for alias, code, _ in self.cases:
            expected = list(lex(code, get_lexer_by_name(alias)))
            for encoding in ("utf-8", "utf-16"):
                with self.subTest(language=alias, encoding=encoding):
                    lexer = get_lexer_by_name(alias, encoding=encoding)
                    self.assertEqual(list(lex(code.encode(encoding), lexer)), expected)

    def test_html_preserves_source_text(self):
        for alias, code, _ in self.cases:
            with self.subTest(language=alias):
                html = highlight(code, get_lexer_by_name(alias), HtmlFormatter(nowrap=True))
                fragment = ElementTree.fromstring(f"<pre>{html}</pre>")
                self.assertEqual("".join(fragment.itertext()), code)


class ComponentTests(unittest.TestCase):
    def test_python_lexer_lookup(self):
        self.assertIsInstance(get_lexer_by_name("py"), PythonLexer)
        self.assertIsInstance(get_lexer_for_filename("example.py"), PythonLexer)
        self.assertIsInstance(get_lexer_for_mimetype("text/x-python"), PythonLexer)

    def test_guess_python_from_shebang(self):
        lexer = guess_lexer("#!/usr/bin/env python3\nprint(42)\n")
        self.assertIsInstance(lexer, PythonLexer)

    def test_html_formatter_lookup(self):
        self.assertIsInstance(get_formatter_by_name("html"), HtmlFormatter)
        self.assertIsInstance(get_formatter_for_filename("example.html"), HtmlFormatter)

    def test_style_and_css_selector(self):
        formatter = HtmlFormatter(style="monokai")
        self.assertIs(formatter.style, get_style_by_name("monokai"))
        self.assertIn(".demo .k ", formatter.get_style_defs(".demo"))

    def test_sql_filter_only_changes_keywords(self):
        lexer = get_lexer_by_name("sql")
        lexer.add_filter("keywordcase", case="upper")
        text = highlight("select 'from' as demo;\n", lexer, get_formatter_by_name("text"))
        self.assertEqual(text, "SELECT 'from' AS demo;\n")

    def test_unknown_component(self):
        for lookup in (get_lexer_by_name, get_formatter_by_name, get_style_by_name):
            with self.subTest(lookup=lookup.__name__):
                with self.assertRaises(ClassNotFound):
                    lookup("missing-demo-component")

    def test_invalid_filter_option(self):
        lexer = get_lexer_by_name("sql")
        with self.assertRaises(OptionError):
            lexer.add_filter("keywordcase", case="invalid")


class EdgeCaseTests(unittest.TestCase):
    def test_empty_token_stream(self):
        for encoding, expected in ((None, ""), ("utf-8", b"")):
            with self.subTest(encoding=encoding):
                formatter = HtmlFormatter(nowrap=True, encoding=encoding)
                self.assertEqual(pygments.format([], formatter), expected)

    def test_missing_lexer_alias(self):
        for alias in ("", None):
            with self.subTest(alias=alias):
                with self.assertRaises(ClassNotFound):
                    get_lexer_by_name(alias)

    def test_whitespace_only_with_stripall(self):
        lexer = PythonLexer(stripall=True, ensurenl=False)
        self.assertEqual(list(lex(" \t\r\n  ", lexer)), [])

    def test_utf8_bom_and_mixed_newlines(self):
        data = "\ufeff甲\r\n乙\r丙\n".encode("utf-8")
        lexer = TextLexer(encoding="utf-8", stripnl=False, ensurenl=False)
        text = highlight(data, lexer, get_formatter_by_name("text"))
        self.assertEqual(text, "甲\n乙\n丙\n")

    def test_truncated_utf8_sequence(self):
        with self.assertRaises(UnicodeDecodeError):
            list(lex(b"abc\xe4\xb8", TextLexer(encoding="utf-8")))

    def test_tabsize_boundaries(self):
        formatter = get_formatter_by_name("text")
        for size, gap in ((-1, "\t"), (0, "\t"), (1, " "), (4, "   ")):
            with self.subTest(tabsize=size):
                result = highlight("a\tb\n", TextLexer(tabsize=size), formatter)
                self.assertEqual(result, f"a{gap}b\n")

    def test_none_tabsize(self):
        with self.assertRaises(OptionError):
            TextLexer(tabsize=None)

    def test_long_line_preserves_escaped_tail(self):
        prefix = "x" * 65_536
        html = highlight(prefix + "<末尾>&\n", TextLexer(), HtmlFormatter(nowrap=True))
        self.assertEqual(html, prefix + "&lt;末尾&gt;&amp;\n")

    def test_large_line_numbers_cross_digit_boundary(self):
        formatter = HtmlFormatter(linenos="inline", linenostart=999_999_999)
        html = highlight("a\nb\n", TextLexer(), formatter)
        self.assertIn('<span class="linenos"> 999999999</span>a', html)
        self.assertIn('<span class="linenos">1000000000</span>b', html)


class ErrorPathTests(unittest.TestCase):
    def test_lex_rejects_lexer_class(self):
        with self.assertRaises(TypeError) as caught:
            lex("x = 1", PythonLexer)
        self.assertIn("lexer instance", str(caught.exception))

    def test_format_rejects_formatter_class(self):
        with self.assertRaises(TypeError) as caught:
            pygments.format([(Name, "x")], HtmlFormatter)
        self.assertIn("formatter instance", str(caught.exception))

    def test_unknown_filename_extension(self):
        filename = "example.no-such-format"
        self.assertIsNone(find_lexer_class_for_filename(filename))
        for lookup in (get_lexer_for_filename, get_formatter_for_filename):
            with self.subTest(lookup=lookup.__name__):
                with self.assertRaises(ClassNotFound):
                    lookup(filename)

    def test_unknown_mime_type(self):
        with self.assertRaises(ClassNotFound):
            get_lexer_for_mimetype("application/x-missing-demo-language")

    def test_unknown_filter(self):
        name = "missing-demo-filter"
        self.assertIsNone(find_filter_class(name))
        with self.assertRaises(ClassNotFound):
            PythonLexer().add_filter(name)

    def test_invalid_html_options(self):
        for key, value in (("nowrap", "maybe"), ("linenostart", "first"), ("hl_lines", 3)):
            with self.subTest(option=key):
                with self.assertRaises(OptionError) as caught:
                    HtmlFormatter(**{key: value})
                self.assertIn(key, str(caught.exception))

    def test_raiseonerror_rejects_non_exception_class(self):
        with self.assertRaises(OptionError):
            PythonLexer().add_filter("raiseonerror", excclass=str)

    def test_unrecognized_character_with_and_without_raiseonerror(self):
        lexer = PythonLexer()
        code = "x = $\n"
        self.assertIn((Error, "$"), list(lex(code, lexer)))
        lexer.add_filter("raiseonerror")
        with self.assertRaises(ErrorToken) as caught:
            list(lex(code, lexer))
        self.assertEqual(caught.exception.args, ("$",))

    def test_token_missing_value(self):
        with self.assertRaises(ValueError):
            pygments.format([(Name,)], HtmlFormatter())

    def test_unencodable_output(self):
        formatter = get_formatter_by_name("text", encoding="ascii")
        with self.assertRaises(UnicodeEncodeError):
            highlight("中文\n", TextLexer(), formatter)


def run_example(filename):
    path = Path(__file__).resolve().parent / "examples_local" / filename
    output = StringIO()
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
        runpy.run_path(str(path), run_name="__main__")
    return output.getvalue()


class ComposeExampleTests(unittest.TestCase):
    def test_counts_repeated_keywords_and_subtypes(self):
        code = "from math import pi\nimport sys\nif True:\n    pass\n"
        self.assertEqual(count_keywords(code), {
            "from": 1, "import": 2, "if": 1, "True": 1, "pass": 1,
        })

    def test_ignores_keywords_in_strings_comments_and_identifiers(self):
        code = 'import_count = "from if"  # return True\n'
        self.assertEqual(count_keywords(code), {})

    def test_empty_source(self):
        self.assertEqual(count_keywords(""), {})

    def test_json_report(self):
        report = json.loads(run_example("ex05_compose.py"))
        self.assertEqual(report["file"], "ex02_more.py")
        self.assertEqual(report["keywords"], {"True": 1, "from": 4, "if": 1, "import": 5})
        self.assertEqual(report["total"], sum(report["keywords"].values()))


class OptionsExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ElementTree.fromstring(run_example("ex06_options.py"))

    def test_inline_line_numbers_start_at_41(self):
        numbers = self.html.findall(".//pre//span[@class='src-linenos']")
        self.assertEqual([span.text for span in numbers], ["41", "42"])

    def test_only_second_line_is_highlighted(self):
        highlighted = self.html.findall(".//span[@class='src-hll']")
        self.assertEqual(len(highlighted), 1)
        line = highlighted[0]
        self.assertEqual(line.findtext("span[@class='src-linenos']"), "42")
        self.assertIn("print(x)", "".join(line.itertext()))

    def test_prefixed_token_classes_and_debug_titles(self):
        for css_class, title, text in (
            ("src-mi", "Literal.Number.Integer", "42"),
            ("src-nb", "Name.Builtin", "print"),
        ):
            with self.subTest(token=text):
                span = self.html.find(f".//span[@class='{css_class}']")
                self.assertIsNotNone(span)
                self.assertEqual(span.get("title"), title)
                self.assertEqual(span.text, text)


if __name__ == "__main__":
    unittest.main()

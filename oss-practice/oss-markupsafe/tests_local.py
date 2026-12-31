"""Run the local edge cases with `python3 tests_local.py -v`."""

import sys
import unittest
from pathlib import Path

# Use this checkout even when another version of MarkupSafe is installed.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from markupsafe import escape
from markupsafe import escape_silent
from markupsafe import Markup
from markupsafe import safe_format


class TestMarkupEdges(unittest.TestCase):
    def assert_markup(self, result: object, expected: str) -> None:
        self.assertIsInstance(result, Markup)
        self.assertEqual(result, expected)

    def test_nested_markup_preserves_tags_and_entities(self) -> None:
        html = "<em>A &amp; B</em>"
        nested = Markup(Markup(html))
        self.assert_markup(nested, html)
        self.assert_markup(escape(nested), html)

    def test_nested_template_escapes_only_plain_text(self) -> None:
        inner = Markup("<em>{}</em>").format("A & B")
        outer = Markup("<p>{} {}</p>").format(inner, "<访客>")
        self.assert_markup(outer, "<p><em>A &amp; B</em> &lt;访客&gt;</p>")

    def test_unicode_survives_escaping(self) -> None:
        for text in ("café", "中文", "e\u0301", "👩\u200d💻"):
            with self.subTest(text=text):
                self.assert_markup(
                    escape(f"""<{text}>&'"{text}"""),
                    f"&lt;{text}&gt;&amp;&#39;&#34;{text}",
                )

    def test_none_conversion(self) -> None:
        self.assert_markup(Markup(None), "None")
        self.assert_markup(escape(None), "None")
        self.assert_markup(escape_silent(None), "")
        self.assert_markup(escape_silent(0), "0")

    def test_safe_format_missing_named_field(self) -> None:
        with self.assertRaises(KeyError) as error:
            safe_format("{name} {status}", name="<访客>")
        self.assertEqual(error.exception.args, ("status",))

    def test_direct_number_concatenation_raises(self) -> None:
        tag = Markup("<br>")
        for number in (0, 42, -3.5):
            with self.subTest(number=number):
                with self.assertRaises(TypeError):
                    _ = tag + number
                with self.assertRaises(TypeError):
                    _ = number + tag

    def test_concatenation_after_number_conversion(self) -> None:
        self.assert_markup(Markup("<b>") + str(42) + Markup("</b>"), "<b>42</b>")
        self.assert_markup(escape(-3.5) + Markup("<br>"), "-3.5<br>")


if __name__ == "__main__":
    unittest.main()

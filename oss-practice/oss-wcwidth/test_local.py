"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import wcwidth as w

if Path(w.__file__).resolve() != ROOT / "wcwidth" / "__init__.py":
    raise ImportError("测试必须使用当前项目的 wcwidth 包")

# 示例会调整导入路径，导入后恢复测试进程的路径。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class TestUnicodeWidth(unittest.TestCase):
    def test_single_codepoint(self):
        for char, expected in [("A", 1), ("中", 2), ("\u0301", 0), ("\t", -1)]:
            with self.subTest(char=char):
                self.assertEqual(w.wcwidth(char), expected)

    def test_empty_string(self):
        self.assertEqual(w.wcswidth(""), 0)
        self.assertEqual(w.width(""), 0)

    def test_mixed_text_and_prefix(self):
        self.assertEqual(w.wcswidth("A中文"), 5)
        self.assertEqual(w.wcswidth("A中文", n=2), 3)

    def test_combining_accent(self):
        self.assertEqual(w.wcswidth("e\u0301"), 1)
        with self.assertRaises(TypeError):
            w.wcwidth("e\u0301")

    def test_grapheme_clusters(self):
        text = "e\u0301👩\u200d💻"
        self.assertEqual(list(w.iter_graphemes(text)), ["e\u0301", "👩\u200d💻"])
        self.assertEqual(w.wcswidth(text), 3)

    def test_ambiguous_width(self):
        self.assertEqual(w.wcwidth("①"), 1)
        self.assertEqual(w.wcwidth("①", ambiguous_width=2), 2)

    def test_terminal_correction(self):
        # 显式指定终端，避免测试结果随运行环境变化。
        self.assertEqual(w.wcswidth("☰"), 2)
        self.assertEqual(w.wcstwidth("☰", term_program="vte"), 1)


class TestGraphemeCases(unittest.TestCase):
    # 每行给出预期的字素簇、码点总数和显示列数。拼接字素簇得到测试输入。
    cases = (
        (("A", "中"), 2, 3),
        (("é",), 1, 1),
        (("e\u0301",), 2, 1),
        (("e\u0301\u0327", "文"), 4, 3),
        (("♀\ufe0f",), 2, 2),
        (("👍🏽",), 2, 2),
        (("🇨🇳", "🇯🇵"), 4, 4),
        (("程", "序", "员", "e\u0301", "👩\u200d💻"), 8, 9),
    )

    def test_forward_and_reverse_segmentation(self):
        for clusters, _, _ in self.cases:
            text = "".join(clusters)
            with self.subTest(text=text):
                self.assertEqual(tuple(w.iter_graphemes(text)), clusters)
                self.assertEqual(tuple(w.iter_graphemes_reverse(text)), clusters[::-1])

    def test_codepoints_and_display_width(self):
        for clusters, codepoints, columns in self.cases:
            text = "".join(clusters)
            with self.subTest(text=text):
                self.assertEqual(len(text), codepoints)
                self.assertEqual(w.wcswidth(text), columns)
                self.assertEqual(w.width(text), columns)

    def test_backspace_removes_one_cluster_at_a_time(self):
        for clusters, _, _ in self.cases:
            text = "".join(clusters)
            with self.subTest(text=text):
                pos = len(text)
                for cluster in reversed(clusters):
                    start = w.grapheme_boundary_before(text, pos)
                    self.assertEqual(text[start:pos], cluster)
                    pos = start
                self.assertEqual(pos, 0)


class TestTerminalText(unittest.TestCase):
    def test_tab_stops(self):
        text = "中\tA"
        self.assertEqual(w.wcswidth(text), -1)
        self.assertEqual(w.width(text, tabsize=4), 5)
        self.assertEqual(w.width(text, tabsize=8), 9)
        self.assertEqual(w.width(text, control_codes="ignore"), 3)

    def test_strict_newline(self):
        with self.assertRaises(ValueError):
            w.width("A\nB", control_codes="strict")

    def test_color_sequences(self):
        text = "\x1b[31m中文\x1b[0m"
        self.assertEqual(w.width(text), 4)
        self.assertEqual(w.strip_sequences(text), "中文")
        self.assertEqual(list(w.iter_sequences(text)), [
            ("\x1b[31m", True), ("中文", False), ("\x1b[0m", True)
        ])

    def test_carriage_return_overwrites_text(self):
        self.assertEqual(w.width("abc\rX"), 3)
        self.assertEqual(w.clip("abc\rX"), "Xbc")


class TestLayout(unittest.TestCase):
    def test_alignment_by_columns(self):
        self.assertEqual(w.ljust("中文", 6, "."), "中文..")
        self.assertEqual(w.rjust("中文", 6, "."), "..中文")
        self.assertEqual(w.center("中文", 6, "."), ".中文.")

    def test_alignment_preserves_long_text(self):
        for align in (w.ljust, w.rjust, w.center):
            with self.subTest(align=align.__name__):
                self.assertEqual(align("中文", 3), "中文")

    def test_wrap_wide_text(self):
        self.assertEqual(w.wrap("中文字符", width=4), ["中文", "字符"])

    def test_wrap_preserves_color_across_lines(self):
        lines = w.wrap("\x1b[31mhello world\x1b[0m", width=5)
        self.assertEqual(lines, ["\x1b[31mhello\x1b[0m", "\x1b[31mworld\x1b[0m"])

    def test_clip_by_columns(self):
        self.assertEqual(w.clip("A中文B", 1, 5), "中文")
        self.assertEqual(w.clip("A中文B", 1, 4, fillchar="."), "中.")


class TestEdgeCases(unittest.TestCase):
    def test_empty_layout(self):
        self.assertEqual(w.wrap(""), [])
        self.assertEqual(w.clip(""), "")
        self.assertEqual(w.center("", 3, "."), "...")

    def test_empty_graphemes(self):
        self.assertEqual(list(w.iter_graphemes("")), [])
        self.assertEqual(list(w.iter_graphemes_reverse("")), [])
        self.assertEqual(w.grapheme_boundary_before("", 0), 0)

    def test_none_means_to_end(self):
        text = "A中e\u0301"
        self.assertEqual(w.wcswidth(text, n=None), 4)
        self.assertEqual(list(w.iter_graphemes(text, start=1, end=None)), ["中", "e\u0301"])

    def test_none_as_text_is_rejected(self):
        # 纯 Python 实现和可选 C 扩展对错误类型的检查方式不同。
        with self.assertRaises((AttributeError, TypeError)):
            w.wcswidth(None)

    def test_prefix_length_bounds(self):
        for n, expected in [(-1, 0), (0, 0), (sys.maxsize, 3)]:
            with self.subTest(n=n):
                self.assertEqual(w.wcswidth("中A", n=n), expected)

    def test_control_at_prefix_boundary(self):
        self.assertEqual(w.wcswidth("中\t", n=1), 2)
        self.assertEqual(w.wcswidth("中\t", n=2), -1)

    def test_nul_and_control_ranges(self):
        self.assertEqual(w.wcwidth("\x00"), 0)
        self.assertEqual(w.wcswidth("A\x00中"), 3)
        for char in ("\x01", "\x1f", "\x7f", "\x80", "\x9f"):
            with self.subTest(char=char):
                self.assertEqual(w.wcwidth(char), -1)

    def test_extreme_ambiguous_width_is_clamped(self):
        self.assertEqual(w.wcwidth("①", ambiguous_width=-(10**100)), 1)
        self.assertEqual(w.wcwidth("①", ambiguous_width=10**100), 2)

    def test_long_mixed_text(self):
        text = "A中e\u0301" * 10_000
        self.assertEqual(w.wcswidth(text), 40_000)
        self.assertEqual(w.width(text), 40_000)

    def test_empty_clip_ranges(self):
        for start, end in [(2, 2), (3, 1), (5, 10)]:
            with self.subTest(start=start, end=end):
                self.assertEqual(w.clip("中文", start, end), "")

    def test_clip_outside_text(self):
        self.assertEqual(w.clip("中文", start=-1, end=sys.maxsize), "中文")
        self.assertEqual(w.clip("中文", start=2, end=-1), "文")
        with self.assertRaises(ValueError):
            w.clip("中文", end=-2)

    def test_nonpositive_wrap_width(self):
        for width in (0, -1):
            with self.subTest(width=width), self.assertRaises(ValueError):
                w.wrap("中文", width=width)

    def test_wrap_narrower_than_one_character(self):
        self.assertEqual(w.wrap("中文", width=1), ["中", "文"])


class TestErrorPaths(unittest.TestCase):
    def test_wcwidth_rejects_integer_codepoint(self):
        with self.assertRaises(TypeError):
            w.wcwidth(65)

    def test_wcswidth_rejects_string_length(self):
        with self.assertRaises(TypeError):
            w.wcswidth("中文", n="1")

    def test_ambiguous_width_requires_integer(self):
        with self.assertRaises(TypeError):
            w.wcwidth("①", ambiguous_width=1.5)

    def test_illegal_control_returns_minus_one_or_raises(self):
        text = "A\x7fB"  # DEL
        self.assertEqual(w.wcswidth(text), -1)
        self.assertEqual(w.wcstwidth(text, term_program=False), -1)
        with self.assertRaises(ValueError):
            w.width(text, control_codes="strict")

    def test_strict_cursor_left_past_start(self):
        # “中”占 2 列，光标左移 3 列会越过行首。
        for func in (w.width, w.clip):
            with self.subTest(func=func.__name__), self.assertRaises(ValueError):
                func("中\x1b[3D", control_codes="strict")

    def test_strict_alignment_rejects_clear_screen(self):
        for align in (w.ljust, w.rjust, w.center):
            with self.subTest(align=align.__name__), self.assertRaises(ValueError):
                align("A\x1b[2JB", 6, control_codes="strict")

    def test_wrap_rejects_unknown_line_break_mode(self):
        with self.assertRaisesRegex(ValueError, "line_break"):
            w.wrap("中文", line_break="unknown")

    def test_wrap_rejects_oversized_placeholder(self):
        # “省略”只有两个码点，但占 4 列，超出 3 列的限制。
        with self.assertRaisesRegex(ValueError, "placeholder"):
            w.wrap("一二三四", width=3, max_lines=1, placeholder="省略")

    def test_strict_text_sizing_rejects_invalid_parameters(self):
        for params in ("s", "unknown=1", "w=abc", "s=8"):
            with self.subTest(params=params), self.assertRaises(ValueError):
                w.width(f"\x1b]66;{params};A\x07", control_codes="strict")

    def test_incomplete_hyperlink_returns_none(self):
        # 有 OSC 8 开始序列和链接文字，但缺少结束序列。
        self.assertIsNone(w.Hyperlink.parse("\x1b]8;;#item\x07商品"))


class TestComposeExample(unittest.TestCase):
    def setUp(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        self.lines = output.getvalue().splitlines()

    def test_ex05_textwrap_exceeds_display_limit(self):
        self.assertIn("textwrap.wrap", self.lines[0])
        self.assertEqual(self.lines[1:3], [
            "23 列  > 按 Enter 保存，按 Esc",
            " 8 列  > 取消。",
        ])

    def test_ex05_wcwidth_wrap_reserves_prefix_width(self):
        self.assertIn("wcwidth.wrap", self.lines[3])
        self.assertEqual(self.lines[4:], [
            "17 列  > 按 Enter 保存，",
            "15 列  > 按 Esc 取消。",
        ])
        for row in self.lines[4:]:
            reported, text = row.split(" 列  ", 1)
            self.assertEqual(w.width(text), int(reported))
            self.assertLessEqual(w.width(text), 18)


class TestOptionsExample(unittest.TestCase):
    def test_ex06_ambiguous_width_and_padding(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        self.assertEqual(output.getvalue().splitlines()[:2], [
            "'①A'  {'ambiguous_width': 1}  宽度 2 列  右对齐 '....①A'",
            "'①A'  {'ambiguous_width': 2}  宽度 3 列  右对齐 '...①A'",
        ])

    def test_ex06_terminal_correction_and_padding(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.main()
        self.assertEqual(output.getvalue().splitlines()[2:], [
            "'☰A'  {'term_program': False}  宽度 3 列  右对齐 '...☰A'",
            "'☰A'  {'term_program': 'vte'}  宽度 2 列  右对齐 '....☰A'",
        ])

    def test_ex06_combined_options_keep_six_columns(self):
        options = {"ambiguous_width": 2, "term_program": "vte"}
        with redirect_stdout(StringIO()) as output:
            ex06_options.show("①①☰", **options)
        self.assertIn("宽度 5 列  右对齐 '.①①☰'", output.getvalue())
        self.assertEqual(w.width(".①①☰", **options), 6)


if __name__ == "__main__":
    unittest.main()

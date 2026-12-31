"""用 unittest 验证当前项目中 tabulate 的基本用法和公开 API。"""

import runpy
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
# 示例会把项目目录加入搜索路径，导入后恢复原来的路径。
with patch.object(sys, "path", [str(ROOT), *sys.path]):
    from examples_local.ex05_compose import sales_report
    from examples_local.ex07_unicode import estimated_width
    from tabulate import WIDE_CHARS_MODE, simple_separated_format, tabulate, tabulate_formats


class BasicUsageTests(unittest.TestCase):
    def test_default_table_aligns_text_integers_and_decimals(self):
        rows = [["Pen", 2, 1.5], ["Book", 10, 12.75], ["Eraser", 5, 0.8]]
        self.assertEqual(
            tabulate(rows),
            "------  --  -----\n"
            "Pen      2   1.5\n"
            "Book    10  12.75\n"
            "Eraser   5   0.8\n"
            "------  --  -----",
        )

    def test_grid_with_explicit_headers(self):
        table = tabulate([["Pen", 2]], headers=["Item", "Qty"], tablefmt="grid")
        self.assertEqual(
            table,
            "+--------+-------+\n"
            "| Item   |   Qty |\n"
            "+========+=======+\n"
            "| Pen    |     2 |\n"
            "+--------+-------+",
        )

    def test_first_row_becomes_header(self):
        rows = [["Item", "Qty"], ["Pen", 2], ["Book", 10]]
        self.assertEqual(
            tabulate(rows, headers="firstrow"),
            "Item      Qty\n"
            "------  -----\n"
            "Pen         2\n"
            "Book       10",
        )

    def test_dict_rows_match_columns_by_key(self):
        rows = [{"Item": "Pen", "Qty": 2}, {"Qty": 10, "Item": "Book"}]
        table = tabulate(rows, headers="keys", tablefmt="plain")
        self.assertEqual(
            [line.split() for line in table.splitlines()],
            [["Item", "Qty"], ["Pen", "2"], ["Book", "10"]],
        )

    def test_showindex_adds_zero_based_row_numbers(self):
        table = tabulate([["Pen"], ["Book"]], showindex="always", tablefmt="plain")
        self.assertEqual(table, "0  Pen\n1  Book")


class FormattingTests(unittest.TestCase):
    def test_github_column_alignment(self):
        table = tabulate(
            [["Pen", 2, 1.5]],
            headers=["Item", "Qty", "Price"],
            tablefmt="github",
            colalign=("left", "center", "right"),
        )
        self.assertEqual(
            table,
            "| Item   |  Qty  |   Price |\n"
            "|:-------|:-----:|--------:|\n"
            "| Pen    |   2   |     1.5 |",
        )

    def test_integer_and_float_formats(self):
        table = tabulate([[1200, 1.5]], tablefmt="plain", intfmt=",", floatfmt=".2f")
        self.assertEqual(table, "1,200  1.50")

    def test_float_format_per_column(self):
        table = tabulate([[1.5, 1.5]], tablefmt="plain", floatfmt=(".1f", ".3f"))
        self.assertEqual(table, "1.5  1.500")

    def test_missing_value_placeholder(self):
        table = tabulate([["Pen", None], ["Book", 2]], tablefmt="plain", missingval="-")
        self.assertEqual(table, "Pen   -\nBook  2")

    def test_disable_numparse_only_for_product_codes(self):
        table = tabulate([["1e2", "1e2"]], tablefmt="plain", disable_numparse=[0])
        self.assertEqual(table, "1e2  100")

    def test_builtin_format_names(self):
        self.assertEqual(tabulate_formats, sorted(tabulate_formats))
        self.assertTrue({"simple", "plain", "grid", "github", "html"} <= set(tabulate_formats))

    def test_custom_separator(self):
        fmt = simple_separated_format(" / ")
        table = tabulate([["Pen", 2], ["Box", 3]], tablefmt=fmt)
        self.assertEqual(table, "Pen / 2\nBox / 3")


class EdgeCaseTests(unittest.TestCase):
    def test_empty_input_without_headers(self):
        self.assertEqual(tabulate([]), "")

    def test_none_as_table(self):
        self.assertEqual(tabulate(None), "")

    def test_empty_grid_keeps_explicit_headers(self):
        table = tabulate([], headers=["Item", "Qty"], tablefmt="grid")
        self.assertEqual(
            table,
            "+--------+-------+\n"
            "| Item   | Qty   |\n"
            "+========+=======+\n"
            "+--------+-------+",
        )

    def test_only_none_is_replaced_by_missingval(self):
        table = tabulate([[None], [""], [0]], tablefmt="plain", missingval="N/A")
        self.assertEqual(table, "N/A\n\n  0")

    def test_short_rows_are_padded_with_missing_values(self):
        table = tabulate([["Pen"], ["Box", 3]], tablefmt="plain", missingval="-")
        self.assertEqual(table, "Pen  -\nBox  3")

    def test_large_integers_keep_all_digits(self):
        value = 10**100 + 1
        table = tabulate([[value, -value]], tablefmt="plain")
        self.assertEqual(table, f"{value}  {-value}")

    def test_extreme_floats_in_scientific_notation(self):
        table = tabulate([[1e-300, -1e300]], tablefmt="plain", floatfmt=".2e")
        self.assertEqual(table, "1.00e-300  -1.00e+300")

    def test_nonfinite_floats_are_not_missing(self):
        row = [float("inf"), float("-inf"), float("nan")]
        table = tabulate([row], tablefmt="plain", missingval="N/A")
        self.assertEqual(table, "inf  -inf  nan")

    def test_overflowing_numeric_string_stays_text(self):
        self.assertEqual(tabulate([["1e9999"]], tablefmt="plain"), "1e9999")

    def test_github_escapes_pipes_in_headers_and_cells(self):
        table = tabulate([["A|B"]], headers=["X|Y"], tablefmt="github")
        self.assertEqual(table, "| X\\|Y   |\n|:-------|\n| A\\|B   |")

    def test_wrap_long_word_at_width_one(self):
        table = tabulate([["ABC"]], tablefmt="plain", maxcolwidths=1)
        self.assertEqual(table, "A\nB\nC")

    def test_index_length_must_match_row_count(self):
        with self.assertRaisesRegex(ValueError, "index must be as long"):
            tabulate([["Pen"], ["Book"]], showindex=["A"])


class ErrorPathTests(unittest.TestCase):
    def test_scalar_input_requires_two_dimensional_data(self):
        with self.assertRaisesRegex(TypeError, "two-dimensional data"):
            tabulate(42)

    def test_flat_list_of_numbers_is_not_a_table(self):
        with self.assertRaises(TypeError):
            tabulate([1, 2, 3])

    def test_dict_columns_must_be_iterable(self):
        with self.assertRaisesRegex(TypeError, "two-dimensional data"):
            tabulate({"Item": ["Pen"], "Qty": 2})

    def test_dict_rows_reject_positional_headers(self):
        with self.assertRaisesRegex(ValueError, "headers for a list of dicts"):
            tabulate([{"item": "Pen", "qty": 2}], headers=["Item", "Qty"])

    def test_nonpositive_column_width_is_rejected(self):
        for width in (0, -1):
            with self.subTest(width=width):
                with self.assertRaisesRegex(ValueError, "invalid width"):
                    tabulate([["Pen"]], maxcolwidths=width)

    def test_invalid_header_width_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "invalid width"):
            tabulate([["Pen", 2]], headers=["Item", "Qty"], maxheadercolwidths=[None, -1])

    def test_disable_numparse_rejects_out_of_range_column(self):
        with self.assertRaises(IndexError):
            tabulate([["Pen", 2]], disable_numparse=[2])

    def test_invalid_integer_format_raises_value_error(self):
        with self.assertRaises(ValueError):
            tabulate([[25]], intfmt="?")

    def test_invalid_float_format_falls_back_to_original_text(self):
        table = tabulate([[1.23456789]], tablefmt="plain", floatfmt="?")
        self.assertEqual(table, "1.23456789")

    def test_unknown_table_format_falls_back_to_simple(self):
        rows = [["Pen", 2]]
        self.assertEqual(tabulate(rows, tablefmt="unknown"), tabulate(rows, tablefmt="simple"))

    def test_string_colalign_warns_about_global_alignment(self):
        with self.assertWarnsRegex(UserWarning, "colglobalalign"):
            tabulate([["Pen", 2]], colalign="right")

    def test_string_headersalign_warns_about_global_alignment(self):
        with self.assertWarnsRegex(UserWarning, "headersglobalalign"):
            tabulate([["Pen", 2]], headers=["Item", "Qty"], headersalign="right")


class SalesReportTests(unittest.TestCase):
    def test_combines_sales_and_ranks_by_total_units(self):
        report = sales_report("item,qty\nBook,2\nPen,7\nPen,3\n")
        self.assertEqual(
            report,
            "+--------+--------+---------+---------+\n"
            "|   Rank | Item   |   Units |   Share |\n"
            "+========+========+=========+=========+\n"
            "|      1 | Pen    |      10 |   83.3% |\n"
            "|      2 | Book   |       2 |   16.7% |\n"
            "+--------+--------+---------+---------+",
        )

    def test_quoted_item_name_with_comma(self):
        report = sales_report('item,qty\n"Pen, blue",4\n')
        self.assertIn("|      1 | Pen, blue |       4 |  100.0% |", report)

    def test_no_sales_records(self):
        for text in ("", "item,qty\n"):
            with self.subTest(text=text):
                self.assertEqual(sales_report(text), "暂无销量。")

    def test_zero_total_avoids_division_by_zero(self):
        self.assertEqual(sales_report("item,qty\nPen,0\nBook,0\n"), "暂无销量。")

    def test_invalid_quantity_raises_value_error(self):
        with self.assertRaises(ValueError):
            sales_report("item,qty\nPen,unknown\n")


class PackingOptionsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # ex06 在主程序中生成表格，直接捕获脚本输出，保留单元格的对齐空格。
        output = StringIO()
        script = ROOT / "examples_local" / "ex06_options.py"
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
            runpy.run_path(str(script), run_name="__main__")
        cls.lines = output.getvalue().splitlines()
        cls.cells = [line.split("|")[1:-1] for line in cls.lines[4:] if line.startswith("|")]

    def test_headers_wrap_and_center_independently(self):
        self.assertEqual(
            self.lines[1:3],
            ["|  Item  |    Packing    |  Units  |", "|        |     notes     |  left   |"],
        )

    def test_notes_wrap_at_word_boundaries(self):
        notes = [row[1].strip() for row in self.cells]
        self.assertEqual(
            notes,
            [
                "Pack in sets", "of ten and", "seal each bag",
                "Protect each", "cover with a", "paper sleeve",
                "Keep dry and", "store out of", "direct light",
            ],
        )

    def test_top_center_and_bottom_alignment(self):
        positions = [
            (i, item.strip(), qty.strip())
            for i, (item, _, qty) in enumerate(self.cells)
            if item.strip() or qty.strip()
        ]
        self.assertEqual(positions, [(0, "Pen", "30"), (4, "Book", "12"), (8, "Eraser", "8")])


class UnicodeTableTests(unittest.TestCase):
    # ex07 的商品名及其预计终端占格数。
    names_and_widths = (("Pen", 3), ("铅笔", 4), ("A4纸", 4), ("Ａ４纸", 6))

    def test_estimated_width(self):
        for name, width in self.names_and_widths:
            with self.subTest(name=name):
                self.assertEqual(estimated_width(name), width)

    def test_grid_column_alignment(self):
        for name, width in self.names_and_widths:
            # 第二行将列宽固定为 8 格。未启用宽字符支持时，库按码点数补空格。
            padding = 8 - (width if WIDE_CHARS_MODE else len(name))
            for align, left in (("left", 0), ("center", padding // 2), ("right", padding)):
                with self.subTest(name=name, align=align):
                    table = tabulate([[name], ["ABCDEFGH"]], tablefmt="grid", colalign=(align,))
                    cell = " " * left + name + " " * (padding - left)
                    self.assertEqual(table.splitlines()[1], f"| {cell} |")

    def test_escaping_preserves_unicode_text(self):
        cases = (
            ("plain", "铅笔|Ａ４ & 纸"),
            ("github", r"铅笔\|Ａ４ & 纸"),
            ("pipe", r"铅笔\|Ａ４ & 纸"),
            ("html", "铅笔|Ａ４ &amp; 纸"),
            ("unsafehtml", "铅笔|Ａ４ & 纸"),
        )
        for fmt, expected in cases:
            with self.subTest(tablefmt=fmt):
                table = tabulate([["铅笔|Ａ４ & 纸"]], tablefmt=fmt)
                self.assertIn(expected, table)


if __name__ == "__main__":
    unittest.main()

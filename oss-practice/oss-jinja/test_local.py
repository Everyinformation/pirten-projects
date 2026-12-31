"""本地 Jinja 核心 API 测试。运行 python3 -B -m unittest -v test_local。"""

import runpy
import sys
import unittest
from contextlib import redirect_stdout
from decimal import Decimal
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
# 未安装 MarkupSafe 时，使用同级项目的源码。
sys.path.append(str(ROOT.parent / "oss-markupsafe" / "src"))

import jinja2
from jinja2.exceptions import FilterArgumentError

if Path(jinja2.__file__).resolve() != SRC / "jinja2" / "__init__.py":
    raise ImportError("测试必须使用本项目 src/jinja2 下的 Jinja")


class TemplateTests(unittest.TestCase):
    def test_render_with_keywords_and_mapping(self):
        template = jinja2.Template("Hello, {{ name }}!")
        self.assertEqual(template.render(name="Jinja"), "Hello, Jinja!")
        self.assertEqual(template.render({"name": "Python"}), "Hello, Python!")

    def test_empty_template(self):
        self.assertEqual(jinja2.Template("").render(), "")

    def test_loop_filter_and_empty_branch(self):
        template = jinja2.Template(
            "{% for row in rows %}{{ row.name|upper }}:{{ row.quantity }}"
            "{% if not loop.last %}, {% endif %}"
            "{% else %}无需补货{% endfor %}"
        )
        rows = [{"name": "pen", "quantity": 8}, {"name": "folder", "quantity": 3}]
        self.assertEqual(template.render(rows=rows), "PEN:8, FOLDER:3")
        self.assertEqual(template.render(rows=[]), "无需补货")

    def test_generate_and_stream(self):
        template = jinja2.Template("合计 {{ count }} 件")
        self.assertEqual("".join(template.generate(count=11)), "合计 11 件")
        self.assertEqual("".join(template.stream(count=11)), "合计 11 件")

    def test_default_undefined(self):
        template = jinja2.Template("[{{ item }}] {{ item is defined }}")
        self.assertEqual(template.render(), "[] False")
        self.assertEqual(template.render(item=""), "[] True")

    def test_strict_undefined(self):
        env = jinja2.Environment(undefined=jinja2.StrictUndefined)
        template = env.from_string("{{ item }}")
        self.assertEqual(template.render(item=""), "")
        with self.assertRaisesRegex(jinja2.UndefinedError, "item"):
            template.render()

    def test_syntax_error_line(self):
        with self.assertRaises(jinja2.TemplateSyntaxError) as error:
            jinja2.Environment().from_string("清单\n{{ item")
        self.assertEqual(error.exception.lineno, 2)


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        templates = {
            "base.html": "<p>{% block body %}{% endblock %}</p>",
            "note.html": (
                '{% extends "base.html" %}'
                "{% block body %}{{ text }}{% endblock %}"
            ),
            "note.txt": "{{ text }}",
        }
        self.env = jinja2.Environment(
            loader=jinja2.DictLoader(templates),
            autoescape=jinja2.select_autoescape(),
        )

    def test_template_inheritance(self):
        template = self.env.get_template("note.html")
        self.assertEqual(template.render(text="库存充足"), "<p>库存充足</p>")

    def test_autoescape_by_extension(self):
        text = "A & B <C>"
        html = self.env.get_template("note.html")
        plain = self.env.get_template("note.txt")
        self.assertEqual(html.render(text=text), "<p>A &amp; B &lt;C&gt;</p>")
        self.assertEqual(plain.render(text=text), text)

    def test_select_template_fallback(self):
        template = self.env.select_template(["missing.txt", "note.txt", "note.html"])
        self.assertEqual(template.name, "note.txt")

    def test_missing_template(self):
        with self.assertRaises(jinja2.TemplateNotFound) as error:
            self.env.get_template("missing.txt")
        self.assertEqual(error.exception.name, "missing.txt")

    def test_custom_filter(self):
        self.env.filters["units"] = lambda count: f"{count} 件"
        template = self.env.from_string("库存 {{ stock|units }}")
        self.assertEqual(template.render(stock=4), "库存 4 件")

    def test_compile_expression(self):
        needs_restock = self.env.compile_expression("stock < target")
        self.assertIs(needs_restock(stock=4, target=12), True)
        self.assertIs(needs_restock(stock=10, target=10), False)


class EdgeCaseTests(unittest.TestCase):
    def test_none_is_defined_in_strict_mode(self):
        env = jinja2.Environment(undefined=jinja2.StrictUndefined)
        template = env.from_string("{{ item is defined }} / {{ item is none }}")
        self.assertEqual(template.render(item=None), "True / True")
        self.assertEqual(template.render(), "False / False")

    def test_default_filter_with_falsy_values(self):
        template = jinja2.Template(
            "{{ value|default('缺省') }} / {{ value|default('缺省', true) }}"
        )
        self.assertEqual(template.render(), "缺省 / 缺省")
        for value in (None, "", 0, False, [], {}):
            with self.subTest(value=value):
                self.assertEqual(template.render(value=value), f"{value} / 缺省")

    def test_empty_sequence_filters(self):
        env = jinja2.Environment()
        for name in ("first", "last", "min", "max"):
            with self.subTest(filter=name):
                self.assertTrue(jinja2.is_undefined(env.call_filter(name, [])))
        self.assertEqual(env.call_filter("sum", []), 0)
        self.assertEqual(env.call_filter("join", []), "")

    def test_sum_preserves_large_integer_precision(self):
        template = jinja2.Template("{{ values|sum }}")
        large = 10**100
        self.assertEqual(template.render(values=[large, 1, -large]), "1")

    def test_truncate_unicode_at_length_limit(self):
        template = jinja2.Template("{{ text|truncate(4, true, '…', 0) }}")
        self.assertEqual(template.render(text="文具清单"), "文具清单")
        self.assertEqual(template.render(text="文具清单表"), "文具清…")
        self.assertEqual(template.render(text="笔" * 10000), "笔笔笔…")

    def test_select_template_empty_candidates(self):
        env = jinja2.Environment(loader=jinja2.DictLoader({"note.txt": "内容"}))
        with self.assertRaises(jinja2.TemplatesNotFound) as error:
            env.select_template([])
        self.assertEqual(error.exception.templates, [])

    def test_expression_missing_value_and_explicit_none(self):
        env = jinja2.Environment()
        self.assertIsNone(env.compile_expression("item")())
        lookup = env.compile_expression("item", undefined_to_none=False)
        self.assertTrue(jinja2.is_undefined(lookup()))
        self.assertIsNone(lookup(item=None))


class ErrorPathTests(unittest.TestCase):
    def test_expression_with_trailing_tokens(self):
        with self.assertRaises(jinja2.TemplateSyntaxError):
            jinja2.Environment().compile_expression("stock < target extra")

    def test_unknown_filter_at_compile_time(self):
        with self.assertRaises(jinja2.TemplateAssertionError) as error:
            jinja2.Environment().from_string("库存\n{{ stock|unknown_units }}")
        self.assertEqual(error.exception.lineno, 2)
        self.assertIn("unknown_units", str(error.exception))

    def test_arithmetic_with_missing_variable(self):
        template = jinja2.Template("{{ target - stock }}")
        with self.assertRaisesRegex(jinja2.UndefinedError, "stock"):
            template.render(target=12)

    def test_invalid_round_method(self):
        template = jinja2.Template("{{ value|round(method=method) }}")
        with self.assertRaises(FilterArgumentError):
            template.render(value=3.5, method="invalid")

    def test_invalid_number_uses_filter_default(self):
        env = jinja2.Environment()
        for name, default in (("int", 0), ("float", 0.0)):
            with self.subTest(filter=name):
                self.assertEqual(env.call_filter(name, "abc"), default)
                self.assertEqual(env.call_filter(name, "abc", args=[-1]), -1)

    def test_get_template_without_loader(self):
        with self.assertRaisesRegex(TypeError, "loader"):
            jinja2.Environment().get_template("note.txt")

    def test_conflicting_template_list_options(self):
        env = jinja2.Environment(loader=jinja2.DictLoader({"note.txt": "内容"}))
        with self.assertRaisesRegex(TypeError, "extensions.*filter_func"):
            env.list_templates(extensions=["txt"], filter_func=lambda name: True)

    def test_all_template_candidates_missing(self):
        env = jinja2.Environment(loader=jinja2.DictLoader({}))
        candidates = ["custom.html", "fallback.html"]
        with self.assertRaises(jinja2.TemplatesNotFound) as error:
            env.select_template(candidates)
        self.assertEqual(error.exception.templates, candidates)


def run_example(filename):
    """执行示例的主程序，保留实际配置和输出，并隔离它对导入路径的修改。"""
    path = ROOT / "examples_local" / filename
    with patch.object(sys, "path", sys.path.copy()), redirect_stdout(StringIO()) as out:
        namespace = runpy.run_path(str(path), run_name="__main__")
    return namespace, out.getvalue()


class ComposeExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example, cls.output = run_example("ex05_compose.py")

    def test_csv_quoted_name_and_decimal_subtotal(self):
        rows = self.example["read_order"](
            'name,stock,target,unit_price\r\n"笔, 黑色",1,4,0.10\r\n'
        )
        self.assertEqual(
            rows,
            [{"name": "笔, 黑色", "quantity": 3, "subtotal": Decimal("0.30")}],
        )

    def test_skip_stock_at_or_above_target(self):
        rows = self.example["read_order"](
            "name,stock,target,unit_price\n便签纸,5,5,1.20\n铅笔,7,5,0.80\n"
        )
        self.assertEqual(rows, [])

    def test_empty_order(self):
        rows = self.example["read_order"]("")
        self.assertEqual(
            self.example["template"].render(rows=rows),
            "文具补货单\n库存充足，无需补货。\n合计 0.00 元",
        )

    def test_order_numbering_and_money(self):
        self.assertEqual(
            self.output,
            "文具补货单\n"
            "1. 蓝色中性笔 × 8 件，小计 20.00 元\n"
            "2. 文件夹, A4 × 3 件，小计 12.60 元\n"
            "合计 32.60 元\n",
        )


class OptionsExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example, cls.output = run_example("ex06_options.py")

    def render(self, setting, item="铅笔"):
        env = self.example[setting]
        return env.from_string(self.example["SOURCE"]).render(item=item)

    def test_block_whitespace(self):
        self.assertEqual(self.render("base"), "清单\n  \n  - 铅笔\n  \n结束")
        self.assertEqual(self.render("stripped"), "清单\n\n  - 铅笔\n\n结束")
        self.assertEqual(self.render("trimmed"), "清单\n  - 铅笔\n结束")

    def test_trailing_newline_and_crlf(self):
        self.assertEqual(self.render("trailing"), "清单\n  - 铅笔\n结束\n")
        self.assertEqual(self.render("crlf"), "清单\r\n  - 铅笔\r\n结束\r\n")

    def test_empty_item_leaves_no_blank_line(self):
        self.assertEqual(self.render("trimmed", item=""), "清单\n结束")
        self.assertEqual(self.render("crlf", item=None), "清单\r\n结束\r\n")

    def test_show_makes_line_endings_visible(self):
        lines = self.output.splitlines()
        self.assertEqual(len(lines), 5)
        self.assertEqual(
            lines[-1], f"+ newline_sequence=CRLF -> {self.render('crlf')!r}"
        )


class UnicodeExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        example, _ = run_example("ex07_unicode.py")
        cls.template = example["template"]

    def test_nfc_preserves_text_and_code_point_count(self):
        cases = [
            ("空字符串", "", 0),
            ("中英混排", "中文ABC", 5),
            ("扩展汉字", "𠮷", 1),
            ("全角字母", "ＡＢ", 2),
            ("肤色修饰符", "👍🏽", 2),
            ("零宽连接符", "👩\u200d💻", 3),
        ]
        for label, text, count in cases:
            with self.subTest(case=label):
                expected = f"{text}（{count}）"
                self.assertEqual(
                    self.template.render(文本=text), f"{expected}→ {expected}"
                )

    def test_nfc_composes_code_points(self):
        cases = [
            ("重音", "e\u0301", "é", 2, 1),
            ("拼音双重音标", "u\u0308\u0301", "ǘ", 3, 1),
            ("韩文字母", "\u1100\u1161\u11a8", "각", 3, 1),
            ("混合文本", "咖啡 Cafe\u0301", "咖啡 Café", 8, 7),
        ]
        for label, text, normalized, before, after in cases:
            with self.subTest(case=label):
                self.assertEqual(
                    self.template.render(文本=text),
                    f"{text}（{before}）→ {normalized}（{after}）",
                )


if __name__ == "__main__":
    unittest.main()

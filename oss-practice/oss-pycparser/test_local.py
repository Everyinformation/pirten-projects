"""本地 pycparser 的基本用法与核心 API 测试。"""

import json
import sys
import unittest
from io import StringIO
from pathlib import Path
from subprocess import CalledProcessError, check_output
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

# 优先使用本文件所在仓库的源码。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from examples_local.ex05_compose import CallCounter
from pycparser import CParser, c_ast, parse_file
from pycparser.c_generator import CGenerator
from pycparser.c_lexer import CLexer
from pycparser.c_parser import Coord, ParseError


class TestParser(unittest.TestCase):
    def test_declaration(self):
        tree = CParser().parse("int count = 3;", filename="count.c")
        self.assertIsInstance(tree, c_ast.FileAST)
        (decl,) = tree.ext
        self.assertIsInstance(decl, c_ast.Decl)
        self.assertEqual(decl.name, "count")
        self.assertEqual(decl.type.type.names, ["int"])
        self.assertEqual(decl.coord, Coord("count.c", 1, 5))
        self.assertIsInstance(decl.init, c_ast.Constant)
        self.assertEqual((decl.init.type, decl.init.value), ("int", "3"))

    def test_function_definition(self):
        tree = CParser().parse("int inc(int x) { return x + 1; }")
        (func,) = tree.ext
        self.assertIsInstance(func, c_ast.FuncDef)
        self.assertEqual(func.decl.name, "inc")
        self.assertEqual(func.decl.type.args.params[0].name, "x")
        (statement,) = func.body.block_items
        self.assertIsInstance(statement, c_ast.Return)
        expr = statement.expr
        self.assertIsInstance(expr, c_ast.BinaryOp)
        self.assertEqual((expr.left.name, expr.op, expr.right.value), ("x", "+", "1"))

    def test_typedef_and_pointer(self):
        tree = CParser().parse("typedef unsigned int Index; Index *p;")
        alias, decl = tree.ext
        self.assertIsInstance(alias, c_ast.Typedef)
        self.assertEqual(alias.name, "Index")
        self.assertIsInstance(decl.type, c_ast.PtrDecl)
        self.assertEqual(decl.type.type.type.names, ["Index"])

    def test_empty_input(self):
        self.assertEqual(CParser().parse("").ext, [])

    def test_syntax_error_location(self):
        with self.assertRaisesRegex(ParseError, r"broken\.c:1:15"):
            CParser().parse("int x = (1 + 2;", filename="broken.c")


class TestEdgeCases(unittest.TestCase):
    def test_whitespace_only(self):
        tree = CParser().parse(" \t\r\n\f\v ")
        self.assertEqual(tree.ext, [])
        self.assertEqual(CGenerator().visit(tree), "")

    def test_none_source_is_not_empty_text(self):
        with self.assertRaises(TypeError):
            CParser().parse(None)

    def test_empty_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "empty.c"
            path.touch()
            tree = parse_file(str(path), parser=None)
        self.assertIsInstance(tree, c_ast.FileAST)
        self.assertEqual(tree.ext, [])

    def test_omitted_for_clauses(self):
        tree = CParser().parse("void f(void) { for (;;) break; }")
        loop = tree.ext[0].body.block_items[0]
        self.assertIsNone(loop.init)
        self.assertIsNone(loop.cond)
        self.assertIsNone(loop.next)
        self.assertIsInstance(loop.stmt, c_ast.Break)
        self.assertEqual(loop.children(), (("stmt", loop.stmt),))

    def test_extreme_integer_spellings(self):
        # 解析器保留字面量文本，不计算数值或检查机器整数范围。
        for literal in ("0", "18446744073709551615ULL", "9" * 5000):
            with self.subTest(length=len(literal)):
                tree = CParser().parse(f"unsigned long long n = {literal};")
                self.assertEqual(tree.ext[0].init.value, literal)

    def test_empty_and_escaped_strings(self):
        for literal in ('""', r'"\x41" "B"'):
            with self.subTest(literal=literal):
                tree = CParser().parse(f"const char *s = {literal};")
                self.assertEqual(tree.ext[0].init.value, literal)
                self.assertEqual(CGenerator().visit(tree.ext[0].init), literal)

    def test_unexpected_end_of_input(self):
        with self.assertRaises(ParseError):
            CParser().parse("int f(void) { return 1;")

    def test_reuse_after_lexical_error(self):
        parser = CParser()
        with self.assertRaisesRegex(ParseError, "Invalid octal constant"):
            parser.parse("typedef int T; int n = 09;")
        # 上一次解析中注册的类型名不应影响下一次解析。
        tree = parser.parse("int T = 0;")
        self.assertEqual(tree.ext[0].name, "T")
        self.assertEqual(tree.ext[0].init.value, "0")


class TestErrorPaths(unittest.TestCase):
    def test_unknown_dialect(self):
        with self.assertRaisesRegex(ValueError, "Unknown dialect"):
            CParser(dialect="invalid")

    def test_missing_initializer(self):
        with self.assertRaisesRegex(ParseError, "Invalid expression"):
            CParser().parse("int x = ;")

    def test_typedef_conflict_in_same_scope(self):
        with self.assertRaisesRegex(ParseError, "previously declared as typedef"):
            CParser().parse("typedef int T; int T;")

    def test_unprocessed_directive(self):
        with self.assertRaisesRegex(ParseError, "Directives not supported"):
            CParser().parse("#define SIZE 4\nint values[SIZE];")

    def test_lexical_error_uses_line_directive(self):
        source = '#line 42 "original.c"\nint x = @;'
        with self.assertRaisesRegex(ParseError, r"original\.c:42:9: Illegal character"):
            CParser().parse(source, filename="preprocessed.i")

    def test_lexer_reports_and_skips_illegal_character(self):
        on_error = Mock()
        lexer = CLexer(error_func=on_error)
        lexer.input("int\n@x;")
        self.assertEqual([t.value for t in iter(lexer.token, None)], ["int", "x", ";"])
        on_error.assert_called_once_with("Illegal character '@'", 2, 1)

    def test_missing_file(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "missing.c"
            with self.assertRaises(FileNotFoundError) as caught:
                parse_file(str(path))
            self.assertEqual(caught.exception.filename, str(path))

    def test_invalid_file_encoding(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.c"
            path.write_bytes(b"int x;\xff")
            with self.assertRaises(UnicodeDecodeError):
                parse_file(str(path), encoding="utf-8")

    def test_preprocessor_cannot_start(self):
        with patch("pycparser.check_output", side_effect=FileNotFoundError("cpp")):
            with self.assertRaisesRegex(RuntimeError, "Unable to invoke 'cpp'"):
                parse_file("input.c", use_cpp=True)

    def test_preprocessor_nonzero_exit(self):
        error = CalledProcessError(1, ["cpp", "input.c"])
        with patch("pycparser.check_output", side_effect=error):
            with self.assertRaises(CalledProcessError) as caught:
                parse_file("input.c", use_cpp=True)
        self.assertEqual(caught.exception.returncode, 1)


class TestFileParsing(unittest.TestCase):
    def test_parse_file_with_c23_parser(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "flags.c"
            path.write_text("bool enabled = true;\n", encoding="utf-8")
            tree = parse_file(
                str(path), parser=CParser(dialect="c23"), encoding="utf-8"
            )

        (decl,) = tree.ext
        self.assertEqual(decl.coord.file, str(path))
        self.assertEqual(decl.name, "enabled")
        self.assertEqual((decl.init.type, decl.init.value), ("bool", "true"))

    def test_parse_file_with_preprocessor(self):
        # 模拟预处理器输出，测试无需安装外部 C 工具。
        with patch("pycparser.check_output", return_value="int size = 4;") as cpp:
            tree = parse_file("size.c", use_cpp=True, cpp_args=["-DSIZE=4"])
        cpp.assert_called_once_with(
            ["cpp", "-DSIZE=4", "size.c"], universal_newlines=True
        )
        self.assertEqual(tree.ext[0].init.value, "4")


class TestAST(unittest.TestCase):
    def test_named_children_and_iteration(self):
        tree = CParser().parse("int x; int y;")
        first, second = tree.ext
        self.assertEqual(tree.children(), (("ext[0]", first), ("ext[1]", second)))
        self.assertEqual(list(tree), [first, second])

    def test_show_to_buffer(self):
        tree = CParser().parse("int x;", filename="sample.c")
        buffer = StringIO()
        tree.show(buf=buffer, attrnames=True, showcoord=True)
        self.assertIn("Decl: name=x", buffer.getvalue())
        self.assertIn("sample.c:1:5", buffer.getvalue())

    def test_visitor_finds_nested_calls(self):
        calls = []

        class CallVisitor(c_ast.NodeVisitor):
            def visit_FuncCall(self, node):
                calls.append(node.name.name)
                self.generic_visit(node)

        tree = CParser().parse("void refresh(void) { display(read_percent()); }")
        CallVisitor().visit(tree)
        self.assertEqual(calls, ["display", "read_percent"])


class TestLexerAndGenerator(unittest.TestCase):
    def test_token_stream(self):
        lexer = CLexer(lambda msg, line, column: self.fail(f"{line}:{column} {msg}"))
        lexer.input("int x;")
        tokens = [(t.type, t.value) for t in iter(lexer.token, None)]
        self.assertEqual(tokens, [("INT", "int"), ("ID", "x"), ("SEMI", ";")])

    def test_generate_and_reparse_preserves_grouping(self):
        parser = CParser()
        tree = parser.parse("int result = (1 + 2) * 3;")
        code = CGenerator(reduce_parentheses=True).visit(tree)
        expr = parser.parse(code).ext[0].init
        self.assertEqual(expr.op, "*")
        self.assertEqual(expr.left.op, "+")
        self.assertEqual(expr.right.value, "3")


def run_example(filename):
    """在独立进程中捕获示例的完整输出，包括 Node.show() 写入的内容。"""
    script = Path(__file__).resolve().parent / "examples_local" / filename
    return check_output(
        [sys.executable, "-I", "-B", "-S", "-X", "utf8", str(script)],
        encoding="utf-8",
    )


class TestEx05Compose(unittest.TestCase):
    def test_nested_and_repeated_calls(self):
        visitor = CallCounter()
        visitor.visit(CParser().parse("void f(void) { show(read()); show(0); }"))
        self.assertEqual(visitor.counts, {"show": 2, "read": 1})
        self.assertEqual(visitor.counts.total(), 3)

    def test_member_call_still_visits_arguments(self):
        visitor = CallCounter()
        visitor.visit(CParser().parse("void f(void) { obj.send(read()); }"))
        self.assertEqual(visitor.counts, {"read": 1})

    def test_prototypes_and_definitions_are_not_calls(self):
        visitor = CallCounter()
        visitor.visit(CParser().parse("int f(void); int f(void) { return 0; }"))
        self.assertEqual(visitor.counts, {})

    def test_json_report(self):
        report = json.loads(run_example("ex05_compose.py"))
        self.assertEqual(
            report["by_name"], {"read_percent": 2, "show_percent": 2, "warn_low": 1}
        )
        self.assertEqual(report["total_sites"], 5)


class TestEx06Options(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lines = run_example("ex06_options.py").splitlines()

    def test_parentheses_by_option(self):
        self.assertEqual(
            self.lines[:4],
            [
                "reduce_parentheses=False",
                "int result = (2 * 3) - (8 - 5);",
                "reduce_parentheses=True",
                "int result = 2 * 3 - (8 - 5);",
            ],
        )

    def test_both_outputs_preserve_grouping(self):
        for code in (self.lines[1], self.lines[3]):
            with self.subTest(code=code):
                expr = CParser().parse(code).ext[0].init
                left, right = expr.left, expr.right
                self.assertEqual((expr.op, left.op, right.op), ("-", "*", "-"))
                self.assertEqual((left.left.value, left.right.value), ("2", "3"))
                self.assertEqual((right.left.value, right.right.value), ("8", "5"))

    def test_show_offset_field_names_and_attributes(self):
        self.assertIn("  BinaryOp: op=-", self.lines)
        self.assertIn("    BinaryOp <left>: op=*", self.lines)
        self.assertIn("    BinaryOp <right>: op=-", self.lines)
        self.assertIn("      Constant <right>: type=int, value=5", self.lines)


class TestUnicodeCases(unittest.TestCase):
    def test_string_literal_round_trip(self):
        literals = (
            '"中文"',
            'u8"你好"',
            r'u8"\u4F60\u597D"',
            'u"温度"',
            r'U"\U0001F600"',
            'L"宽字符"',
        )
        for literal in literals:
            with self.subTest(literal=literal):
                parser = CParser()
                tree = parser.parse(f"const void *text = {literal};")
                value = tree.ext[0].init
                self.assertIsInstance(value, c_ast.Constant)
                self.assertEqual((value.type, value.value), ("string", literal))
                generated = CGenerator().visit(tree)
                self.assertEqual(parser.parse(generated).ext[0].init.value, literal)

    def test_adjacent_string_literals(self):
        # 固定长度的 \u 转义可以直接拼接，\x 转义可能吞掉后续十六进制数字。
        cases = (
            ('"你" "好"', '"你好"'),
            ('"你" u8"好"', 'u8"你好"'),
            (r'"\u4F60" "A"', r'"\u4F60A"'),
            (r'u8"\x41" "B"', r'u8"\x41" "B"'),
        )
        for source, expected in cases:
            with self.subTest(source=source):
                tree = CParser().parse(f"const char *text = {source};")
                self.assertEqual(tree.ext[0].init.value, expected)

    def test_non_ascii_identifier_error_location(self):
        cases = (("温度", 5, "温"), ("temp值", 9, "值"), ("café", 8, "é"))
        for name, column, char in cases:
            with self.subTest(name=name):
                with self.assertRaises(ParseError) as caught:
                    CParser().parse(f"int {name};", filename="identifier.c")
                self.assertIn(
                    f"identifier.c:1:{column}: Illegal character {char!r}",
                    str(caught.exception),
                )


if __name__ == "__main__":
    unittest.main()

"""运行本地源码和示例的测试：python3 -I -B -S test_local.py -v"""

import io
import json
import runpy
import sys
import unicodedata
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
# 示例脚本会修改 sys.path，导入完成后恢复原来的搜索路径。
with patch.object(sys, "path", [str(SRC), str(ROOT), *sys.path]):
    import typing_extensions as te
    from examples_local import ex05_compose, ex06_options, ex07_unicode

if Path(te.__file__).resolve() != SRC / "typing_extensions.py":
    raise ImportError("测试必须使用本项目的 src/typing_extensions.py")


class Point(te.TypedDict):
    x: int
    y: int
    label: te.NotRequired[str]


class CanvasOptions(te.TypedDict, total=False):
    name: te.Required[te.ReadOnly[str]]
    width: int


class TypedDictTests(unittest.TestCase):
    def test_constructor_returns_plain_dict(self):
        point = Point(x=2, y=3)
        self.assertIs(type(point), dict)
        self.assertEqual(point, {"x": 2, "y": 3})

    def test_is_typeddict(self):
        self.assertTrue(te.is_typeddict(Point))
        self.assertFalse(te.is_typeddict(dict))

    def test_not_required_key(self):
        self.assertEqual(Point.__required_keys__, {"x", "y"})
        self.assertEqual(Point.__optional_keys__, {"label"})

    def test_required_readonly_key_with_total_false(self):
        self.assertEqual(CanvasOptions.__required_keys__, {"name"})
        self.assertEqual(CanvasOptions.__optional_keys__, {"width"})
        self.assertEqual(CanvasOptions.__readonly_keys__, {"name"})
        self.assertEqual(CanvasOptions.__mutable_keys__, {"width"})

    def test_type_hints_strip_or_preserve_qualifiers(self):
        self.assertEqual(te.get_type_hints(CanvasOptions), {"name": str, "width": int})
        hints = te.get_type_hints(CanvasOptions, include_extras=True)
        self.assertEqual(hints["name"], te.Required[te.ReadOnly[str]])

    def test_empty_fields(self):
        Empty = te.TypedDict("Empty", {})
        self.assertEqual(Empty(), {})
        self.assertEqual(te.get_type_hints(Empty), {})
        self.assertEqual(Empty.__required_keys__, frozenset())
        self.assertEqual(Empty.__optional_keys__, frozenset())

    def test_non_identifier_keys(self):
        Element = te.TypedDict("Element", {"": str, "class": str, "data-count": int})
        self.assertEqual(Element.__required_keys__, {"", "class", "data-count"})
        self.assertEqual(
            te.get_type_hints(Element), {"": str, "class": str, "data-count": int}
        )

    def test_nullable_value_and_omissible_key(self):
        class Label(te.TypedDict):
            text: te.Optional[str]
            color: te.NotRequired[str]

        self.assertEqual(Label.__required_keys__, {"text"})
        self.assertEqual(Label.__optional_keys__, {"color"})
        self.assertEqual(Label(text=None), {"text": None})


@te.runtime_checkable
class HasPosition(te.Protocol):
    position: Point


class Cursor:
    def __init__(self) -> None:
        self.position: Point = {"x": 0, "y": 0}

    def move(self, dx: int, dy: int) -> te.Self:
        self.position["x"] += dx
        self.position["y"] += dy
        return self


class ProtocolAndSelfTests(unittest.TestCase):
    def test_protocol_members(self):
        self.assertTrue(te.is_protocol(HasPosition))
        self.assertFalse(te.is_protocol(Cursor))
        self.assertEqual(te.get_protocol_members(HasPosition), {"position"})

    def test_structural_instance_check(self):
        self.assertIsInstance(Cursor(), HasPosition)
        self.assertNotIsInstance(object(), HasPosition)

    def test_empty_protocol_accepts_none(self):
        @te.runtime_checkable
        class EmptyProtocol(te.Protocol):
            pass

        self.assertEqual(te.get_protocol_members(EmptyProtocol), frozenset())
        self.assertIsInstance(None, EmptyProtocol)
        self.assertNotIsInstance(None, HasPosition)

    def test_self_annotation_and_chaining(self):
        self.assertIs(te.get_type_hints(Cursor.move)["return"], te.Self)
        cursor = Cursor()
        self.assertIs(cursor.move(2, 3).move(1, -1), cursor)
        self.assertEqual(cursor.position, {"x": 3, "y": 2})


class TypeAnnotationTests(unittest.TestCase):
    def test_named_tuple_fields_and_default(self):
        class Size(te.NamedTuple):
            width: int
            height: int = 600

        size = Size(800)
        self.assertEqual(size.width, 800)
        self.assertEqual(size, (800, 600))
        self.assertEqual(te.get_type_hints(Size), {"width": int, "height": int})

    def test_annotated_metadata(self):
        pixels = te.Annotated[int, "px"]
        self.assertIs(te.get_origin(pixels), te.Annotated)
        self.assertEqual(te.get_args(pixels), (int, "px"))

    def test_generic_type_arguments(self):
        T = te.TypeVar("T")

        class Box(te.Generic[T]):
            value: T

        self.assertIs(te.get_origin(Box[str]), Box)
        self.assertEqual(te.get_args(Box[str]), (str,))

    def test_typevar_none_default_is_distinct_from_no_default(self):
        T = te.TypeVar("T")
        U = te.TypeVar("U", default=None)
        self.assertFalse(T.has_default())
        self.assertIs(T.__default__, te.NoDefault)
        self.assertTrue(U.has_default())
        self.assertIsNone(U.__default__)

    def test_none_return_annotation(self):
        def clear() -> None:
            pass

        self.assertIsNone(te.get_annotations(clear)["return"])
        self.assertIs(te.get_type_hints(clear)["return"], type(None))

    def test_literal_distinguishes_false_and_zero(self):
        # False == 0，但 Literal 去重时同时考虑类型和值。
        args = te.get_args(te.Literal[False, 0, False, 0])
        self.assertEqual(tuple(type(value) for value in args), (bool, int))
        self.assertEqual(args, (False, 0))

    def test_literal_integers_beyond_64_bits(self):
        limits = te.Literal[-18_446_744_073_709_551_617, 18_446_744_073_709_551_617]
        self.assertEqual(te.get_args(limits), (-(2**64) - 1, 2**64 + 1))

    def test_type_is_predicate(self):
        def is_text(value: object) -> te.TypeIs[str]:
            return isinstance(value, str)

        self.assertEqual(te.get_type_hints(is_text)["return"], te.TypeIs[str])
        self.assertTrue(is_text("画布"))
        self.assertFalse(is_text(42))


class ErrorPathTests(unittest.TestCase):
    def test_typed_dict_rejects_non_string_name(self):
        with self.assertRaisesRegex(TypeError, "typename"):
            te.TypedDict(42, {"x": int})

    def test_typed_dict_rejects_conflicting_options(self):
        with self.assertRaisesRegex(TypeError, "closed.*extra_items"):
            te.TypedDict("Invalid", {}, closed=True, extra_items=int)

    def test_typed_dict_rejects_instance_check(self):
        point = Point(x=1, y=2)
        with self.assertRaises(TypeError):
            isinstance(point, Point)

    def test_protocol_members_rejects_concrete_class(self):
        with self.assertRaises(TypeError):
            te.get_protocol_members(Cursor)

    def test_protocol_instance_check_requires_runtime_checkable(self):
        class StaticPosition(te.Protocol):
            position: Point

        with self.assertRaisesRegex(TypeError, "runtime_checkable"):
            isinstance(Cursor(), StaticPosition)

    def test_protocol_with_data_members_rejects_subclass_check(self):
        with self.assertRaises(TypeError):
            issubclass(Cursor, HasPosition)

    def test_type_is_rejects_multiple_types(self):
        with self.assertRaises(TypeError):
            te.TypeIs[int, str]

    def test_get_annotations_rejects_eval_with_string_format(self):
        with self.assertRaises(ValueError):
            te.get_annotations(Cursor.move, eval_str=True, format=te.Format.STRING)

    def test_unresolved_forward_reference(self):
        ref = te.ForwardRef("MissingPoint")
        with self.assertRaises(NameError):
            te.evaluate_forward_ref(ref, type_params=())

        # FORWARDREF 模式允许名称暂时无法解析，保留原引用。
        result = te.evaluate_forward_ref(ref, type_params=(), format=te.Format.FORWARDREF)
        self.assertIs(result, ref)


class Ex05ComposeTests(unittest.TestCase):
    def test_read_stock_converts_quantities_and_omits_blank_pack_size(self):
        source = io.StringIO("name,on_hand,target,pack_size\n笔,5,24,12\n纸,0,3,\n")
        self.assertEqual(
            ex05_compose.read_stock(source),
            [
                {"name": "笔", "on_hand": 5, "target": 24, "pack_size": 12},
                {"name": "纸", "on_hand": 0, "target": 3},
            ],
        )

    def test_read_stock_accepts_missing_optional_column(self):
        source = io.StringIO("target,name,on_hand\n8,文件夹,2\n")
        self.assertEqual(
            ex05_compose.read_stock(source),
            [{"name": "文件夹", "on_hand": 2, "target": 8}],
        )

    def test_read_stock_reports_missing_required_column(self):
        with self.assertRaisesRegex(ValueError, "target"):
            ex05_compose.read_stock(io.StringIO("name,on_hand\n笔,5\n"))

    def test_read_stock_rejects_invalid_quantity(self):
        with self.assertRaises(ValueError):
            ex05_compose.read_stock(io.StringIO("name,on_hand,target\n笔,未知,24\n"))

    def test_sample_report_rounds_packs_and_skips_stocked_items(self):
        stock = ex05_compose.read_stock(io.StringIO(ex05_compose.SAMPLE_CSV))
        output = io.StringIO()
        ex05_compose.write_report(stock, output)
        self.assertEqual(
            json.loads(output.getvalue()),
            [
                {"name": "签字笔", "shortage": 19, "quantity": 24},
                {"name": "文件夹", "shortage": 3, "quantity": 3},
            ],
        )

    def test_empty_report_is_json_array(self):
        output = io.StringIO()
        ex05_compose.write_report([], output)
        self.assertEqual(json.loads(output.getvalue()), [])


class Ex06OptionsTests(unittest.TestCase):
    def test_total_units(self):
        self.assertEqual(ex06_options.total_units({"笔": 5, "纸": 7}), 12)
        self.assertEqual(ex06_options.total_units({}), 0)

    def test_evaluation_requires_stock_alias(self):
        with self.assertRaisesRegex(NameError, "Stock"):
            te.get_annotations(ex06_options.total_units, eval_str=True)

    def test_annotation_modes(self):
        # 三种参数组合写在脚本入口中，直接运行以验证实际调用的结果。
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(io.StringIO()):
            demo = runpy.run_path(ex06_options.__file__, run_name="__main__")

        self.assertEqual(demo["original"], {"stock": "Stock", "return": int})
        self.assertEqual(demo["text"]["return"], "int")
        # Python 3.14 起，字符串格式可能保留显式字符串标注的引号。
        self.assertIn(demo["text"]["stock"], ("Stock", "'Stock'", '"Stock"'))
        self.assertEqual(demo["resolved"], {"stock": dict[str, int], "return": int})


class Ex07UnicodeTests(unittest.TestCase):
    def test_field_lookup_before_and_after_nfc(self):
        fields = te.get_type_hints(ex07_unicode.DrinkStock)
        # 每行依次给出输入、原始键匹配的类型、NFC 规范化后匹配的类型。
        cases = [
            ("绿茶", int, int),
            ("Café", int, int),
            ("Cafe\u0301", None, int),
            ("Cafe", None, None),
            ("café", None, None),
            ("Ｃａｆé", None, None),
            ("绿茶 ", None, None),
        ]
        for raw, before, after in cases:
            with self.subTest(key=ascii(raw)):
                self.assertIs(fields.get(raw), before)
                normalized = unicodedata.normalize("NFC", raw)
                self.assertIs(fields.get(normalized), after)


if __name__ == "__main__":
    unittest.main()

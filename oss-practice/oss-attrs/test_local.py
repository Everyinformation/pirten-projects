"""attrs 核心 API、边界、错误路径和本地示例测试。

运行命令为 python3 -I -B -S test_local.py -v。
"""

import json
import sys
import unittest
from datetime import date
from pathlib import Path


# 示例也会修改 sys.path，导入后统一恢复原来的搜索路径。
_ROOT = Path(__file__).resolve().parent
_original_path = sys.path.copy()
try:
    sys.path[:0] = [str(_ROOT / "src"), str(_ROOT)]
    import attrs
    from examples_local.ex05_compose import Task as ReportTask, overdue_report
    from examples_local.ex06_options import ProductTag
    from examples_local.ex07_unicode import Product
finally:
    sys.path[:] = _original_path


@attrs.define
class Item:
    name: str = attrs.field(
        converter=str.strip, validator=attrs.validators.min_len(1)
    )
    quantity: int = attrs.field(
        default=1, converter=int, validator=attrs.validators.gt(0)
    )


@attrs.define
class Cart:
    items: list[Item] = attrs.field(
        factory=list,
        validator=attrs.validators.deep_iterable(
            attrs.validators.instance_of(Item)
        ),
    )


@attrs.frozen
class Point:
    x: int
    y: int = 0


class TestClassDefinition(unittest.TestCase):
    def test_init_and_defaults(self):
        item = Item("pencil")
        self.assertEqual(item.name, "pencil")
        self.assertEqual(item.quantity, 1)
        with self.assertRaises(TypeError):
            Item()

    def test_repr_and_equality(self):
        item = Item("pencil", 2)
        self.assertEqual(repr(item), "Item(name='pencil', quantity=2)")
        self.assertEqual(item, Item(name="pencil", quantity=2))
        self.assertNotEqual(item, Item("pencil", 3))

    def test_factory_creates_independent_lists(self):
        first, second = Cart(), Cart()
        first.items.append(Item("pencil"))
        self.assertEqual(second.items, [])

    def test_keyword_only_field(self):
        @attrs.define
        class Label:
            text: str = attrs.field(kw_only=True)

        self.assertEqual(Label(text="A").text, "A")
        with self.assertRaises(TypeError):
            Label("A")

    def test_make_class(self):
        Size = attrs.make_class("Size", ["width", "height"])
        self.assertEqual(attrs.astuple(Size(3, 4)), (3, 4))


class TestConversionAndValidation(unittest.TestCase):
    def test_conversion_before_validation(self):
        item = Item(" pencil ", "3")
        self.assertEqual(item.name, "pencil")
        self.assertEqual(item.quantity, 3)

    def test_invalid_initial_values(self):
        with self.assertRaises(ValueError):
            Item("   ")
        with self.assertRaises(ValueError):
            Item("pencil", "0")

    def test_assignment_converts_and_rejects_invalid_changes(self):
        item = Item("pencil")
        item.quantity = "5"
        self.assertEqual(item.quantity, 5)
        with self.assertRaises(ValueError):
            item.quantity = -1
        self.assertEqual(item.quantity, 5)

    def test_validate_after_in_place_change(self):
        cart = Cart([Item("pencil")])
        attrs.validate(cart)
        # 修改列表内容不会触发字段赋值钩子，需显式校验。
        cart.items.append("eraser")
        with self.assertRaises(TypeError):
            attrs.validate(cart)


class TestInstanceOperations(unittest.TestCase):
    def test_frozen_rejects_assignment(self):
        point = Point(3)
        with self.assertRaises(attrs.exceptions.FrozenInstanceError):
            point.y = 4

    def test_evolve_preserves_original(self):
        point = Point(3)
        moved = attrs.evolve(point, y=4)
        self.assertIsNot(moved, point)
        self.assertEqual(moved, Point(3, 4))
        self.assertEqual(point, Point(3, 0))

    def test_evolve_runs_conversion_and_validation(self):
        item = Item("pencil")
        self.assertEqual(attrs.evolve(item, quantity="2").quantity, 2)
        with self.assertRaises(ValueError):
            attrs.evolve(item, quantity=0)

    def test_nested_asdict_and_astuple(self):
        cart = Cart([Item("pencil", 2)])
        self.assertEqual(
            attrs.asdict(cart), {"items": [{"name": "pencil", "quantity": 2}]}
        )
        self.assertEqual(attrs.astuple(cart), ([("pencil", 2)],))

    def test_asdict_filter(self):
        item = Item("pencil", 2)
        result = attrs.asdict(item, filter=attrs.filters.exclude("quantity"))
        self.assertEqual(result, {"name": "pencil"})

    def test_field_introspection(self):
        self.assertTrue(attrs.has(Item))
        self.assertFalse(attrs.has(dict))
        fields = attrs.fields(Item)
        self.assertEqual([f.name for f in fields], ["name", "quantity"])
        self.assertIs(fields.name.default, attrs.NOTHING)
        self.assertEqual(attrs.fields_dict(Item)["quantity"].default, 1)


class TestEdgeCases(unittest.TestCase):
    def test_empty_and_whitespace_only_names(self):
        for name in ("", "\t\n", "\u3000"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Item(name)

    def test_single_character_after_stripping(self):
        self.assertEqual(Item("\u3000雪\t").name, "雪")

    def test_empty_cart_exports(self):
        cart = Cart(items=[])
        self.assertEqual(attrs.asdict(cart), {"items": []})
        self.assertEqual(attrs.astuple(cart), ([],))

    def test_none_inside_cart(self):
        with self.assertRaises(TypeError):
            Cart([Item("pencil"), None])

    def test_explicit_none_does_not_use_quantity_default(self):
        self.assertEqual(Item("pencil").quantity, 1)
        with self.assertRaises(TypeError):
            Item("pencil", quantity=None)

    def test_optional_field_distinguishes_missing_none_and_zero(self):
        @attrs.define
        class Limit:
            value: int | None = attrs.field(
                default=10,
                converter=attrs.converters.optional(int),
                validator=attrs.validators.optional(attrs.validators.ge(0)),
            )

        self.assertEqual(Limit().value, 10)
        self.assertIsNone(Limit(None).value)
        self.assertEqual(Limit("0").value, 0)
        with self.assertRaises(ValueError):
            Limit("-1")

    def test_extreme_quantities(self):
        large = 10**100 + 1
        item = Item("pencil", str(large))
        self.assertEqual(attrs.asdict(item)["quantity"], large)
        with self.assertRaises(ValueError):
            Item("pencil", -large)

    def test_failed_conversion_preserves_previous_quantity(self):
        item = Item("pencil", 2)
        for value in ("", "1.5", "abc"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    item.quantity = value
                self.assertEqual(item.quantity, 2)


class TestErrorPaths(unittest.TestCase):
    def test_field_rejects_default_with_factory(self):
        with self.assertRaisesRegex(ValueError, "default.*factory"):
            attrs.field(default=0, factory=int)

    def test_field_rejects_non_callable_factory(self):
        with self.assertRaisesRegex(ValueError, "factory.*callable"):
            attrs.field(factory=42)

    def test_required_field_after_default(self):
        with self.assertRaisesRegex(ValueError, "mandatory.*default"):
            attrs.make_class(
                "InvalidItem",
                {"quantity": attrs.field(default=1), "name": attrs.field()},
            )

    def test_make_class_rejects_illegal_field_names(self):
        for name in ("unit-price", "class"):
            with self.subTest(name=name):
                with self.assertRaises(attrs.exceptions.IllegalFieldNameError):
                    attrs.make_class("InvalidItem", [name])

    def test_unknown_boolean_input(self):
        with self.assertRaises(ValueError):
            attrs.converters.to_bool("maybe")

    def test_callable_validator_reports_invalid_value(self):
        @attrs.define
        class Task:
            callback = attrs.field(validator=attrs.validators.is_callable())

        with self.assertRaises(attrs.exceptions.NotCallableError) as error:
            Task("run")
        self.assertEqual(error.exception.value, "run")

    def test_evolve_rejects_unknown_field(self):
        item = Item("pencil", 2)
        with self.assertRaisesRegex(TypeError, "price"):
            attrs.evolve(item, price=5)
        self.assertEqual(item, Item("pencil", 2))

    def test_field_queries_reject_plain_class(self):
        for query in (attrs.fields, attrs.fields_dict):
            with self.subTest(query=query.__name__):
                with self.assertRaises(attrs.exceptions.NotAnAttrsClassError):
                    query(dict)

    def test_exports_reject_plain_dict(self):
        for export in (attrs.asdict, attrs.astuple):
            with self.subTest(export=export.__name__):
                with self.assertRaises(attrs.exceptions.NotAnAttrsClassError):
                    export({"name": "pencil"})


class TestOverdueReport(unittest.TestCase):
    def test_task_converts_input_and_defaults_to_unfinished(self):
        task = ReportTask(title=" 盘点库存 ", due="2026-04-07")
        self.assertEqual(task.title, "盘点库存")
        self.assertEqual(task.due, date(2026, 4, 7))
        self.assertIs(task.done, False)

    def test_invalid_task_fields(self):
        with self.assertRaises(ValueError):
            ReportTask("  ", "2026-04-07")
        with self.assertRaises(ValueError):
            ReportTask("盘点库存", "2026-02-29")
        with self.assertRaises(TypeError):
            ReportTask("盘点库存", "2026-04-07", done="false")

    def test_report_includes_only_unfinished_tasks_before_cutoff(self):
        tasks = [
            {"title": "盘点", "due": "2026-04-07"},
            {"title": "核对", "due": "2026-04-08", "done": True},
            {"title": "补货", "due": "2026-04-09", "done": False},
            {"title": "上架", "due": "2026-04-10"},
            {"title": "发货", "due": "2026-04-11"},
        ]
        result = overdue_report(json.dumps(tasks), date(2026, 4, 10))
        self.assertEqual(
            json.loads(result),
            [
                {"title": "盘点", "due": "2026-04-07", "days_overdue": 3},
                {"title": "补货", "due": "2026-04-09", "days_overdue": 1},
            ],
        )

    def test_days_overdue_across_leap_day(self):
        source = '[{"title": "盘点", "due": "2024-02-28"}]'
        report = json.loads(overdue_report(source, date(2024, 3, 1)))
        self.assertEqual(report[0]["days_overdue"], 2)

    def test_empty_task_list(self):
        result = overdue_report("[]", date(2026, 4, 10))
        self.assertEqual(json.loads(result), [])


class TestProductTag(unittest.TestCase):
    def test_sku_is_the_constructor_alias_for_code(self):
        tag = ProductTag(sku="PEN-01")
        self.assertEqual(tag.code, "PEN-01")
        self.assertEqual(tag.note, "")
        with self.assertRaises(TypeError):
            ProductTag(code="PEN-01")

    def test_note_is_keyword_only(self):
        self.assertEqual(ProductTag("A", note="二号架").note, "二号架")
        with self.assertRaises(TypeError):
            ProductTag("A", "二号架")

    def test_equality_ignores_case_and_note(self):
        tag = ProductTag(sku="PEN-01")
        self.assertEqual(tag, ProductTag(sku="pen-01", note="二号架"))
        self.assertNotEqual(tag, ProductTag(sku="PEN-02"))

    def test_only_code_is_frozen(self):
        tag = ProductTag(sku="PEN-01")
        with self.assertRaises(attrs.exceptions.FrozenAttributeError):
            tag.code = "PEN-02"
        self.assertEqual(tag.code, "PEN-01")
        tag.note = "二号架"
        self.assertEqual(tag.note, "二号架")

    def test_note_hidden_in_repr_but_exported_in_dict(self):
        tag = ProductTag(sku="PEN-01", note="二号架")
        self.assertEqual(repr(tag), "ProductTag(code='PEN-01')")
        self.assertEqual(
            attrs.asdict(tag), {"code": "PEN-01", "note": "二号架"}
        )


class TestUnicodeProduct(unittest.TestCase):
    def test_normalized_names_and_exports(self):
        cases = [
            ("铅笔", "铅笔"),
            ("\u3000Ａ４笔记本📘\u3000", "A4笔记本📘"),
            ("Cafe\u0301 咖啡豆", "Café 咖啡豆"),
            ("①号文件夹", "1号文件夹"),
            ("\t红\u3000蓝\n", "红 蓝"),
            ("钢笔  黑色", "钢笔  黑色"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                product = Product(品名=raw)
                self.assertEqual(product.品名, expected)
                self.assertEqual(attrs.asdict(product), {"品名": expected})
                self.assertEqual(product, Product(品名=expected))

    def test_distinct_names_stay_distinct(self):
        # NFKC 不会统一大小写、删除重音或合并内部空格。
        for left, right in [
            ("Ａ４纸", "a4纸"),
            ("Café", "Cafe"),
            ("红 蓝", "红  蓝"),
        ]:
            with self.subTest(left=left, right=right):
                self.assertNotEqual(Product(left), Product(right))

    def test_invalid_names(self):
        for raw, error in [
            ("", ValueError),
            ("\u3000", ValueError),
            ("\t\u00a0\n", ValueError),
            (None, TypeError),
            (42, TypeError),
        ]:
            with self.subTest(raw=raw), self.assertRaises(error):
                Product(品名=raw)


if __name__ == "__main__":
    unittest.main()

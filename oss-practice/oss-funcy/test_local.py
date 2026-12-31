"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import re
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from operator import mul, sub
from pathlib import Path
from unicodedata import normalize
from unittest.mock import patch

import funcy as f
from examples_local import ex05_compose, ex06_options, ex07_unicode


if Path(f.__file__).resolve() != Path(__file__).resolve().parent / "funcy" / "__init__.py":
    raise ImportError("请从当前项目根目录加载 funcy")


class FunctionTests(unittest.TestCase):
    def test_partial_binds_left_or_right(self):
        self.assertEqual(f.partial(sub, 10)(3), 7)
        self.assertEqual(f.rpartial(sub, 10)(3), -7)

    def test_composition_order(self):
        double = f.partial(mul, 2)
        self.assertEqual(f.compose(f.inc, double)(4), 9)
        self.assertEqual(f.rcompose(f.inc, double)(4), 10)

    def test_empty_composition_preserves_input(self):
        value = []
        self.assertIs(f.compose()(value), value)

    def test_curry_accepts_one_argument_at_a_time(self):
        subtract_from_ten = f.curry(sub)(10)
        self.assertEqual(subtract_from_ten(4), 6)
        self.assertEqual(subtract_from_ten(7), 3)

    def test_combined_predicates(self):
        even_integer = f.all_fn(f.isa(int), f.even)
        self.assertEqual(f.lfilter(even_integer, [1, 2, "4", 6]), [2, 6])


class SequenceTests(unittest.TestCase):
    def test_filter_then_map(self):
        evens = f.lfilter(f.even, range(1, 7))
        self.assertEqual(evens, [2, 4, 6])
        self.assertEqual(f.lmap(f.inc, evens), [3, 5, 7])

    def test_empty_sequence_and_none_first_item(self):
        self.assertIsNone(f.first([]))
        self.assertIsNone(f.first([None]))
        self.assertEqual(f.take(1, []), [])
        self.assertEqual(f.take(1, [None]), [None])

    def test_none_as_mapper_and_predicate(self):
        values = [None, 0, "", 2, "ok"]
        self.assertEqual(f.lmap(None, values), values)
        self.assertEqual(f.lfilter(None, values), [2, "ok"])
        self.assertEqual(f.lfilter(f.notnone, values), [0, "", 2, "ok"])

    def test_take_zero_preserves_iterator(self):
        source = iter([1, 2])
        self.assertEqual(f.take(0, source), [])
        self.assertEqual(list(source), [1, 2])

    def test_large_take_stops_at_end_of_input(self):
        self.assertEqual(f.take(10**9, iter([1, 2])), [1, 2])

    def test_large_signed_integers_keep_exact_sums(self):
        large = 10**100
        self.assertEqual(f.lsums([large, 1, -large]), [large, large + 1, 1])

    def test_lazy_map_consumes_only_requested_items(self):
        source = iter([1, 2, 3])
        mapped = f.map(f.inc, source)
        self.assertEqual(f.take(2, mapped), [2, 3])
        self.assertEqual(next(source), 3)

    def test_take_from_infinite_sequence(self):
        powers = f.iterate(f.partial(mul, 2), 1)
        self.assertEqual(f.take(5, powers), [1, 2, 4, 8, 16])

    def test_regex_filter_matches_literal_dot(self):
        names = ["demo.py", "demoxpy", "demo.txt"]
        self.assertEqual(f.lfilter(r"\.py$", names), ["demo.py"])

    def test_distinct_preserves_first_occurrence(self):
        self.assertEqual(f.ldistinct([3, 1, 3, 2, 1]), [3, 1, 2])

    def test_chunks_and_partition_handle_tail_differently(self):
        items = [1, 2, 3, 4, 5]
        self.assertEqual(f.lchunks(2, items), [[1, 2], [3, 4], [5]])
        self.assertEqual(f.lpartition(2, items), [[1, 2], [3, 4]])

    def test_chunks_reject_nonpositive_size_or_step(self):
        for size, step in [(0, 1), (-1, 1), (2, 0), (2, -1)]:
            with self.subTest(size=size, step=step):
                with self.assertRaises(ValueError):
                    f.lchunks(size, step, [1, 2, 3])


class CollectionTests(unittest.TestCase):
    def test_group_by_index_and_sum_values(self):
        deliveries = [("苹果", 3), ("梨", 2), ("苹果", 4)]
        groups = f.group_by(0, deliveries)
        counts = f.walk_values(f.partial(f.lmap, 1), groups)
        self.assertEqual(counts, {"苹果": [3, 4], "梨": [2]})
        self.assertEqual(f.walk_values(sum, counts), {"苹果": 7, "梨": 2})

    def test_walk_and_select_preserve_container_type(self):
        self.assertEqual(f.walk(f.inc, (1, 2)), (2, 3))
        self.assertEqual(f.select(f.odd, {1, 2, 3}), {1, 3})

    def test_empty_collections_preserve_type(self):
        self.assertEqual(f.walk_values(f.inc, {}), {})
        self.assertEqual(f.select(f.odd, ()), ())
        self.assertEqual(f.walk(f.inc, set()), set())

    def test_get_in_distinguishes_none_from_missing(self):
        data = {"items": [None]}
        missing = object()
        self.assertIsNone(f.get_in(data, ["items", 0], missing))
        self.assertIs(f.get_in(data, ["items", 1], missing), missing)
        self.assertIs(f.get_in(data, ["other"], missing), missing)

    def test_none_in_middle_of_path(self):
        data = {"item": None}
        path = ["item", "stock"]
        with self.assertRaises(TypeError):
            f.get_in(data, path)
        self.assertEqual(f.get_lax(data, path, default=0), 0)

    def test_merge_handles_shared_keys(self):
        first = {"a": 2, "b": 3}
        second = {"b": 4}
        self.assertEqual(f.merge(first, second), {"a": 2, "b": 4})
        self.assertEqual(f.merge_with(sum, first, second), {"a": 2, "b": 7})
        self.assertEqual(first, {"a": 2, "b": 3})

    def test_update_in_leaves_original_unchanged(self):
        original = {"items": [{"stock": 2}]}
        path = ["items", 0, "stock"]
        updated = f.update_in(original, path, f.inc)
        self.assertEqual(f.get_in(updated, path), 3)
        self.assertEqual(original, {"items": [{"stock": 2}]})

    def test_where_and_pluck_active_stock(self):
        items = [
            {"active": True, "stock": 2},
            {"active": False, "stock": 5},
            {"active": True, "stock": 3},
        ]
        active = f.where(items, active=True)
        self.assertEqual(list(f.pluck("stock", active)), [2, 3])


class ErrorPathTests(unittest.TestCase):
    def test_compose_rejects_unsupported_function(self):
        with self.assertRaises(TypeError):
            f.compose(f.inc, object())

    def test_filter_rejects_invalid_regex(self):
        with self.assertRaises(re.error):
            f.lfilter("(", ["demo.py"])

    def test_lazy_map_raises_when_missing_key_is_reached(self):
        counts = f.map({"苹果": 3}, ["苹果", "梨"])
        self.assertEqual(next(counts), 3)
        with self.assertRaises(KeyError) as error:
            next(counts)
        self.assertEqual(error.exception.args, ("梨",))

    def test_strict_zip_rejects_mismatched_lengths(self):
        with self.assertRaises(ValueError):
            f.lzip([1, 2], ["a"], strict=True)

    def test_group_by_rejects_unhashable_key(self):
        with self.assertRaises(TypeError):
            f.group_by(0, [(["苹果", "梨"], 3)])

    def test_merge_rejects_scalars(self):
        with self.assertRaises(TypeError):
            f.merge(1, 2)

    def test_set_in_rejects_out_of_range_list_index(self):
        data = {"stock": [3]}
        with self.assertRaises(IndexError):
            f.set_in(data, ["stock", 1], 7)
        self.assertEqual(data, {"stock": [3]})

    def test_nth_returns_none_for_missing_index(self):
        self.assertIsNone(f.nth(2, [1, 2]))
        self.assertIsNone(f.nth(2, iter([1, 2])))

    def test_silent_returns_none_for_invalid_number(self):
        parse = f.silent(int)
        self.assertEqual(f.lmap(parse, ["12", "bad", None, "0"]), [12, None, None, 0])

    def test_ignore_only_handles_specified_errors(self):
        parse = f.ignore(ValueError, default=-1)(int)
        self.assertEqual(parse("bad"), -1)
        with self.assertRaises(TypeError):
            parse(None)


class ExampleTests(unittest.TestCase):
    def run_example(self, example):
        output = StringIO()
        # 示例会在 main 中修改导入路径，使用副本以免影响其他测试。
        with patch.object(sys, "path", sys.path.copy()), redirect_stdout(output):
            example.main()
        return output.getvalue().splitlines()

    def test_ex05_completed_sales_ranking_and_total(self):
        lines = self.run_example(ex05_compose)
        self.assertEqual(lines[1:], ["铅笔 8 件", "笔记本 4 件", "橡皮 2 件", "合计 14 件"])

    def test_ex05_skips_cancelled_rows_before_parsing_quantity(self):
        csv_data = ex05_compose.SALES_CSV + "铅笔,无效,已取消\n"
        with patch.object(ex05_compose, "SALES_CSV", csv_data):
            lines = self.run_example(ex05_compose)
        self.assertEqual(lines[-1], "合计 14 件")

    def test_ex05_rejects_invalid_completed_quantity(self):
        csv_data = ex05_compose.SALES_CSV + "铅笔,无效,已完成\n"
        with patch.object(ex05_compose, "SALES_CSV", csv_data):
            with self.assertRaises(ValueError):
                self.run_example(ex05_compose)

    def test_ex06_route_after_deduplication(self):
        lines = self.run_example(ex06_options)
        self.assertEqual(lines[-1], "相邻站点 [['A', 'B'], ['B', 'C'], ['C', 'D']]")

    def test_ex06_follow_preserves_records_in_nested_batches(self):
        batches = [[("A", 0)], [], [[("B", 5)]]]
        self.assertEqual(f.lflatten(batches), ["A", 0, "B", 5])
        self.assertEqual(f.lflatten(batches, follow=f.is_list), [("A", 0), ("B", 5)])

    def test_ex06_key_keeps_first_record_in_input_order(self):
        records = [("A", 8), ("B", 10), ("A", 3)]
        self.assertEqual(f.ldistinct(records), records)
        self.assertEqual(f.ldistinct(records, key=0), [("A", 8), ("B", 10)])

    def test_ex06_step_one_includes_overlapping_pairs(self):
        stops = ["A", "B", "C"]
        self.assertEqual(f.lpartition(2, stops), [["A", "B"]])
        self.assertEqual(f.lpartition(2, step=1, seq=stops), [["A", "B"], ["B", "C"]])
        self.assertEqual(f.lpartition(2, step=1, seq=["A"]), [])

    def test_ex07_tag_extraction(self):
        cases = [
            ("", []),
            ("普通文本【】", []),
            ("【中文】【阅读📚】", ["中文", "阅读📚"]),
            ("前言【甲】、【乙】【甲】", ["甲", "乙", "甲"]),
            ("【完整】【未闭合", ["完整"]),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(f.re_all(r"【([^【】]+)】", text), expected)

    def test_ex07_normalization_and_deduplication(self):
        cases = [
            ([], []),
            (["Ｐｙｔｈｏｎ", "Python"], ["Python"]),
            (["Cafe\u0301", "Café"], ["Café"]),
            (["Ａ", "a", "A"], ["A", "a"]),
            (["阅读📚", "第１章", "阅读📚", "第1章"], ["阅读📚", "第1章"]),
        ]
        normalize_tag = f.partial(normalize, "NFKC")
        for tags, expected in cases:
            with self.subTest(tags=tags):
                normalized = f.lmap(normalize_tag, tags)
                self.assertEqual(f.ldistinct(normalized), expected)

    def test_ex07_final_labels(self):
        lines = self.run_example(ex07_unicode)
        self.assertEqual(lines[-1], "最终标签 中文、Python、Café、阅读📚")


if __name__ == "__main__":
    unittest.main()

"""运行本地 Toolz 核心 API 测试：python3 -B -m unittest -v test_local"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import toolz


LOCAL_TOOLZ = Path(__file__).resolve().parent / "toolz" / "__init__.py"
if Path(toolz.__file__).resolve() != LOCAL_TOOLZ:
    raise ImportError("请从项目根目录运行测试，确保使用本地 toolz 包")

# 示例脚本会调整导入路径，导入完成后恢复测试进程的原始路径。
with patch.object(sys, "path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class TestFunctions(unittest.TestCase):
    def test_curry_reuses_bound_arguments(self):
        @toolz.curry
        def scale(x, y, factor=1):
            return (x + y) * factor

        double_sum = scale(factor=2)
        self.assertEqual(double_sum(3)(4), 14)
        self.assertEqual(double_sum(1, 2), 6)

    def test_compose_word_count(self):
        count_words = toolz.compose(toolz.frequencies, str.split, str.lower)
        self.assertEqual(count_words("Cat ox CAT"), {"cat": 2, "ox": 1})

    def test_compose_without_functions_preserves_input(self):
        data = []
        self.assertIs(toolz.compose()(data), data)

    def test_compose_left_runs_in_written_order(self):
        split_words = toolz.compose_left(str.lower, str.split)
        self.assertEqual(split_words("Cat OX"), ["cat", "ox"])

    def test_pipe_with_curried_filter_and_map(self):
        result = toolz.pipe(
            [-2, 0, 3, 5],
            toolz.curried.filter(lambda n: n > 0),
            toolz.curried.map(lambda n: n * 2),
            list,
        )
        self.assertEqual(result, [6, 10])

    def test_memoize_reuses_result_for_same_argument(self):
        calls = []

        @toolz.memoize
        def square(n):
            calls.append(n)
            return n * n

        self.assertEqual([square(3), square(4), square(3)], [9, 16, 9])
        self.assertEqual(calls, [3, 4])


class TestIterables(unittest.TestCase):
    def test_groupby_empty_iterator(self):
        self.assertEqual(toolz.groupby(len, iter(())), {})

    def test_first_on_empty_iterator(self):
        with self.assertRaises(StopIteration):
            toolz.first(iter(()))

    def test_groupby_collects_nonadjacent_words_in_order(self):
        groups = toolz.groupby(len, ["cat", "ox", "dog", "cat"])
        self.assertEqual(groups, {3: ["cat", "dog", "cat"], 2: ["ox"]})
        self.assertEqual(toolz.valmap(len, groups), {3: 3, 2: 1})

    def test_unique_keeps_first_item_for_each_key(self):
        words = ["Cat", "ox", "CAT", "dog", "Ox"]
        distinct = toolz.unique(words, key=str.lower)
        self.assertEqual(list(distinct), ["Cat", "ox", "dog"])

    def test_unique_keeps_one_none_among_falsy_values(self):
        values = [None, 0, "", None, 0, ""]
        self.assertEqual(list(toolz.unique(values)), [None, 0, ""])

    def test_reduceby_sums_quantities_per_item(self):
        orders = [
            {"item": "铅笔", "qty": 2},
            {"item": "橡皮", "qty": 1},
            {"item": "铅笔", "qty": 3},
        ]
        totals = toolz.reduceby(
            "item", lambda n, row: n + row["qty"], orders, init=0
        )
        self.assertEqual(totals, {"铅笔": 5, "橡皮": 1})

    def test_topk_ranks_by_quantity(self):
        items = [("a", 2), ("b", 7), ("c", 4)]
        self.assertEqual(toolz.topk(2, items, key=1), (("b", 7), ("c", 4)))

    def test_topk_orders_large_positive_and_negative_integers(self):
        large = 10**100
        values = [-large, large - 1, large, -large + 1]
        self.assertEqual(toolz.topk(3, values), (large, large - 1, -large + 1))

    def test_take_leaves_remaining_items_in_iterator(self):
        source = iter([1, 2, 3, 4])
        self.assertEqual(list(toolz.take(2, source)), [1, 2])
        self.assertEqual(list(source), [3, 4])

    def test_take_zero_does_not_consume_input(self):
        source = iter([1, 2])
        self.assertEqual(list(toolz.take(0, source)), [])
        self.assertEqual(next(source), 1)

    def test_take_large_limit_stops_at_end_of_input(self):
        self.assertEqual(list(toolz.take(10**9, iter([1, 2]))), [1, 2])

    def test_take_rejects_negative_limit(self):
        with self.assertRaises(ValueError):
            list(toolz.take(-1, [1, 2]))

    def test_partition_handles_short_final_chunk(self):
        data = [1, 2, 3]
        self.assertEqual(list(toolz.partition(2, data)), [(1, 2)])
        self.assertEqual(list(toolz.partition_all(2, data)), [(1, 2), (3,)])

    def test_partition_accepts_none_as_explicit_padding(self):
        self.assertEqual(list(toolz.partition(2, [1], pad=None)), [(1, None)])

    def test_pluck_default_only_replaces_missing_keys(self):
        rows = [{"标签": "纸笔"}, {}, {"标签": ""}, {"标签": None}]
        labels = toolz.pluck("标签", rows, default="未标注")
        self.assertEqual(list(labels), ["纸笔", "未标注", "", None])


class TestDictionaries(unittest.TestCase):
    def test_merge_later_values_take_priority(self):
        original = {"a": 1, "b": 2}
        self.assertEqual(toolz.merge(original, {"a": 5}), {"a": 5, "b": 2})
        self.assertEqual(original, {"a": 1, "b": 2})

    def test_merge_with_sums_orders(self):
        orders = [{"铅笔": 4, "橡皮": 2}, {"铅笔": 3}]
        self.assertEqual(toolz.merge_with(sum, orders), {"铅笔": 7, "橡皮": 2})

    def test_merge_with_empty_orders(self):
        self.assertEqual(toolz.merge_with(sum, []), {})

    def test_valfilter_keeps_only_shortages(self):
        gaps = {"铅笔": 2, "橡皮": 0, "直尺": -5}
        self.assertEqual(toolz.valfilter(lambda gap: gap > 0, gaps), {"铅笔": 2})

    def test_assoc_returns_new_dictionary(self):
        stock = {"铅笔": 5}
        updated = toolz.assoc(stock, "橡皮", 2)
        self.assertEqual(updated, {"铅笔": 5, "橡皮": 2})
        self.assertEqual(stock, {"铅笔": 5})

    def test_update_in_preserves_original_nested_value(self):
        stock = {"文具": {"铅笔": 5}}
        path = ["文具", "铅笔"]
        updated = toolz.update_in(stock, path, lambda n: n + 2)
        self.assertEqual(toolz.get_in(path, updated), 7)
        self.assertEqual(stock, {"文具": {"铅笔": 5}})

    def test_get_in_distinguishes_none_from_missing_key(self):
        stock = {"文具": {"铅笔": None}}
        self.assertIsNone(toolz.get_in(["文具", "铅笔"], stock, default=0))
        self.assertEqual(toolz.get_in(["文具", "橡皮"], stock, default=0), 0)

    def test_update_in_creates_missing_path_in_empty_dict(self):
        stock = {}
        updated = toolz.update_in(stock, ["文具", "铅笔"], lambda n: n + 2, default=0)
        self.assertEqual(updated, {"文具": {"铅笔": 2}})
        self.assertEqual(stock, {})


class TestErrorPaths(unittest.TestCase):
    def test_curry_rejects_non_callable(self):
        with self.assertRaises(TypeError):
            toolz.curry(None)

    def test_curry_propagates_type_error_from_function_body(self):
        @toolz.curry
        def add(x, y):
            return x + y

        add_two = add(2)
        with self.assertRaises(TypeError):
            add_two("3")

    def test_memoize_rejects_unhashable_cache_key(self):
        cached_sum = toolz.memoize(sum)
        with self.assertRaises(TypeError):
            cached_sum([1, 2])

    def test_excepts_handles_only_specified_error(self):
        parse_quantity = toolz.excepts(ValueError, int, lambda error: -1)
        self.assertEqual(parse_quantity("无效"), -1)
        with self.assertRaises(TypeError):
            parse_quantity(None)

    def test_groupby_rejects_unhashable_group_key(self):
        with self.assertRaises(TypeError):
            toolz.groupby("标签", [{"标签": ["文具", "新品"]}])

    def test_pluck_raises_when_missing_field_is_consumed(self):
        labels = toolz.pluck("标签", [{"标签": "文具"}, {}])
        self.assertEqual(next(labels), "文具")
        with self.assertRaises(KeyError) as error:
            next(labels)
        self.assertEqual(error.exception.args, ("标签",))

    def test_take_nth_rejects_zero_step(self):
        with self.assertRaises(ValueError):
            list(toolz.take_nth(0, [1, 2]))

    def test_diff_requires_at_least_two_sequences(self):
        with self.assertRaises(TypeError):
            list(toolz.diff((1, 2)))

    def test_get_out_of_range_with_and_without_default(self):
        with self.assertRaises(IndexError):
            toolz.get(2, [10, 20])
        self.assertIsNone(toolz.get(2, [10, 20], default=None))

    def test_merge_reports_unknown_keyword(self):
        with self.assertRaisesRegex(TypeError, "unknown_option"):
            toolz.merge({"a": 1}, unknown_option=True)

    def test_get_in_invalid_paths_with_and_without_default(self):
        data = {"items": ["铅笔"]}
        cases = [
            (["missing"], KeyError),
            (["items", 1], IndexError),
            (["items", "name"], TypeError),
        ]
        for path, error in cases:
            with self.subTest(path=path):
                self.assertEqual(toolz.get_in(path, data, default="缺失"), "缺失")
                with self.assertRaises(error):
                    toolz.get_in(path, data, no_default=True)


class TestEx05Compose(unittest.TestCase):
    def test_averages_interleaved_zones(self):
        readings = (
            "zone,temp_c,status\n"
            "东棚,20.5,ok\n"
            "西棚,-2.5,ok\n"
            "东棚,22.0,ok\n"
        )
        self.assertEqual(
            ex05_compose.average_by_zone(readings), {"东棚": 21.25, "西棚": -2.5}
        )

    def test_filters_faulty_readings_before_converting_temperatures(self):
        readings = (
            "zone,temp_c,status\n"
            "东棚,,error\n"
            "东棚,18.5,ok\n"
            "西棚,99,error\n"
        )
        self.assertEqual(ex05_compose.average_by_zone(readings), {"东棚": 18.5})

    def test_no_valid_readings_returns_empty_dict(self):
        for rows in ("", "东棚,,error\n"):
            with self.subTest(rows=rows):
                self.assertEqual(
                    ex05_compose.average_by_zone("zone,temp_c,status\n" + rows), {}
                )

    def test_invalid_temperature_marked_ok_raises(self):
        with self.assertRaises(ValueError):
            ex05_compose.average_by_zone("zone,temp_c,status\n东棚,无效,ok\n")


class TestEx06Options(unittest.TestCase):
    def test_example_reports_all_four_join_modes(self):
        # match 定义在 main 内，截取传给 print 的结果列表来检查实际配对。
        with patch("builtins.print") as output:
            ex06_options.main()

        expected = [
            [("PEN", "pen")],
            [("PEN", "pen"), ("RULER", None)],
            [("PEN", "pen"), (None, "TAPE")],
            [("PEN", "pen"), (None, "TAPE"), ("RULER", None)],
        ]
        self.assertEqual(output.call_count, len(expected))
        for call, pairs in zip(output.call_args_list, expected):
            with self.subTest(mode=call.args[0]):
                self.assertCountEqual(call.args[1], pairs)

    def test_casefold_preserves_all_original_spellings(self):
        pairs = toolz.join(str.casefold, ["Pen", "PEN"], str.casefold, ["pen"])
        self.assertCountEqual(pairs, [("Pen", "pen"), ("PEN", "pen")])

    def test_full_join_pads_only_the_missing_side(self):
        for catalog, inventory, expected in [
            ([], ["TAPE"], [(None, "TAPE")]),
            (["RULER"], [], [("RULER", None)]),
        ]:
            with self.subTest(catalog=catalog, inventory=inventory):
                pairs = toolz.join(
                    str.casefold, catalog, str.casefold, inventory,
                    left_default=None, right_default=None,
                )
                self.assertEqual(list(pairs), expected)


class TestEx07Unicode(unittest.TestCase):
    def test_tag_key_normalization(self):
        cases = [
            ("茶具Ａ款", "茶具a款"),
            ("Cafe\u0301", "café"),
            ("Straße", "strasse"),
            ("绿茶🍵", "绿茶🍵"),
        ]
        for tag, expected in cases:
            with self.subTest(tag=tag):
                self.assertEqual(ex07_unicode.tag_key(tag), expected)

    def test_unique_keeps_first_spelling_in_input_order(self):
        cases = [
            ([], []),
            (["茶具Ａ款", "茶具a款", "茶具A款"], ["茶具Ａ款"]),
            (["Cafe\u0301", "绿茶", "Café"], ["Cafe\u0301", "绿茶"]),
            (["绿茶", "綠茶", "绿茶"], ["绿茶", "綠茶"]),
        ]
        for tags, expected in cases:
            with self.subTest(tags=tags):
                result = toolz.unique(tags, key=ex07_unicode.tag_key)
                self.assertEqual(list(result), expected)

    def test_countby_counts_all_normalized_tags(self):
        cases = [
            ([], {}),
            (["", "Ａ", "", "a"], {"": 2, "a": 2}),
            (["Café", "CAFE", "Cafe\u0301"], {"café": 2, "cafe": 1}),
            (["绿茶", "綠茶", "绿茶"], {"绿茶": 2, "綠茶": 1}),
        ]
        for tags, expected in cases:
            with self.subTest(tags=tags):
                self.assertEqual(toolz.countby(ex07_unicode.tag_key, tags), expected)


if __name__ == "__main__":
    unittest.main()

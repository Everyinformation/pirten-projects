"""在项目根目录运行 python3 -B -m unittest -v test_local。"""

import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta
from io import StringIO
from json import JSONDecodeError
from pathlib import Path
from unittest.mock import Mock, patch

from boltons.cacheutils import LRI, LRU
from boltons.dictutils import OrderedMultiDict
from boltons.jsonutils import JSONLIterator
from boltons.pathutils import augpath
from boltons.queueutils import HeapPriorityQueue, SortedPriorityQueue
from boltons.strutils import bytes2human, ellipsize, is_uuid, slugify
from boltons.tableutils import Table

# iterutils 在导入时初始化标识符生成器，使用虚构的主机名。
with patch("socket.gethostname", return_value="test-host"):
    from boltons.iterutils import (
        PathAccessError, backoff, chunked, get_path, remap, unique_iter, windowed,
    )

# 两个示例会把项目根目录插入 sys.path，导入后恢复原列表。
with patch("sys.path", sys.path.copy()):
    from examples_local import ex05_compose, ex06_options


class StringTests(unittest.TestCase):
    def test_slugify_defaults(self):
        self.assertEqual(slugify("Hello, World!"), "hello_world")

    def test_slugify_custom_separator_and_case(self):
        self.assertEqual(slugify("Café / Python", delim="-", lower=False), "Café-Python")

    def test_slugify_empty_and_punctuation_only(self):
        self.assertEqual(slugify(""), "")
        self.assertEqual(slugify("  !!!  "), "_")
        self.assertEqual(slugify("\t?!", delim="-"), "-")

    def test_ellipsize_includes_suffix_in_limit(self):
        self.assertEqual(ellipsize("学习笔记", max_len=3), "学习…")
        self.assertEqual(ellipsize("学习笔记", max_len=4), "学习笔记")

    def test_ellipsize_long_word_at_minimum_length(self):
        word = "字" * 10_000
        self.assertEqual(ellipsize(word, max_len=2), "字…")
        with self.assertRaises(ValueError):
            ellipsize(word, max_len=1)

    def test_invalid_uuid_returns_false(self):
        for value in ("not-a-uuid", "z" * 32, None):
            with self.subTest(value=value):
                self.assertIs(is_uuid(value), False)

    def test_bytes2human_rejects_nonfinite_sizes(self):
        for size in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(size=size), self.assertRaises(ValueError):
                bytes2human(size)


class CacheTests(unittest.TestCase):
    def test_lru_computes_missing_value_once(self):
        lookup = Mock(side_effect=slugify)
        cache = LRU(on_miss=lookup)
        self.assertEqual(cache["Python Basics"], "python_basics")
        self.assertEqual(cache["Python Basics"], "python_basics")
        lookup.assert_called_once_with("Python Basics")
        self.assertEqual((cache.hit_count, cache.miss_count), (1, 1))

    def test_none_is_cached_at_capacity_one(self):
        lookup = Mock(return_value=None)
        cache = LRU(max_size=1, on_miss=lookup)
        self.assertIsNone(cache["a"])
        self.assertIsNone(cache["a"])
        lookup.assert_called_once_with("a")
        cache["b"] = 0
        self.assertNotIn("a", cache)
        self.assertEqual(cache["b"], 0)

    def test_nonpositive_capacity_is_invalid(self):
        for size in (0, -1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                LRU(max_size=size)

    def test_noncallable_miss_handler_is_rejected(self):
        with self.assertRaises(TypeError):
            LRU(on_miss="lookup")

    def test_failed_lookup_is_retried_without_evicting_existing_value(self):
        lookup = Mock(side_effect=[RuntimeError("lookup failed"), 2])
        cache = LRU(max_size=1, on_miss=lookup)
        cache["old"] = 1
        with self.assertRaisesRegex(RuntimeError, "lookup failed"):
            cache["new"]
        self.assertEqual(dict(cache), {"old": 1})
        self.assertEqual(cache["new"], 2)
        self.assertEqual(dict(cache), {"new": 2})

    def test_read_affects_lru_but_not_lri_eviction(self):
        for cache_type, remaining in [(LRU, {"a", "c"}), (LRI, {"b", "c"})]:
            with self.subTest(cache=cache_type.__name__):
                cache = cache_type(max_size=2)
                cache["a"] = 1
                cache["b"] = 2
                self.assertEqual(cache["a"], 1)
                cache["c"] = 3
                self.assertEqual(set(cache), remaining)


class OrderedMultiDictTests(unittest.TestCase):
    def setUp(self):
        self.pairs = [("tag", "python"), ("sort", "new"), ("tag", "tools")]
        self.params = OrderedMultiDict(self.pairs)

    def test_latest_value_and_all_values(self):
        self.assertEqual(self.params["tag"], "tools")
        self.assertEqual(self.params.getlist("tag"), ["python", "tools"])

    def test_multi_preserves_pair_order_or_groups_by_key(self):
        self.assertEqual(self.params.items(), [("tag", "tools"), ("sort", "new")])
        self.assertEqual(self.params.items(multi=True), self.pairs)
        self.assertEqual(
            self.params.todict(multi=True), {"tag": ["python", "tools"], "sort": ["new"]}
        )

    def test_add_appends_and_assignment_replaces(self):
        self.params.add("tag", "docs")
        self.assertEqual(self.params.getlist("tag"), ["python", "tools", "docs"])
        self.params["tag"] = "new"
        self.assertEqual(self.params.getlist("tag"), ["new"])

    def test_empty_addlist_does_not_create_a_key(self):
        self.params.addlist("empty", iter([]))
        self.assertNotIn("empty", self.params)
        self.assertEqual(self.params.items(multi=True), self.pairs)

    def test_getlist_distinguishes_missing_and_stored_none(self):
        self.assertEqual(self.params.getlist("note"), [])
        self.assertIsNone(self.params.getlist("note", default=None))
        self.params.add("note", None)
        self.assertEqual(self.params.getlist("note", default=None), [None])

    def test_poplast_missing_key_preserves_pairs(self):
        with self.assertRaises(KeyError):
            self.params.poplast("missing")
        self.assertIsNone(self.params.poplast("missing", default=None))
        self.assertEqual(self.params.items(multi=True), self.pairs)


class IterationTests(unittest.TestCase):
    def test_chunked_partial_and_padded_batches(self):
        self.assertEqual(chunked([1, 2, 3], 2), [[1, 2], [3]])
        self.assertEqual(chunked([1, 2, 3], 2, fill=0), [[1, 2], [3, 0]])

    def test_chunked_empty_and_none_inputs(self):
        self.assertEqual(chunked([], 2, fill=None), [])
        self.assertEqual(chunked([0], 2, fill=None), [[0, None]])
        with self.assertRaises(TypeError):
            chunked(None, 2)

    def test_zero_chunk_count_leaves_iterator_untouched(self):
        source = iter([1, 2, 3])
        self.assertEqual(chunked(source, 2, count=0), [])
        self.assertEqual(list(source), [1, 2, 3])

    def test_chunked_rejects_nonpositive_sizes(self):
        for size in (0, -1):
            with self.subTest(size=size), self.assertRaises(ValueError):
                chunked([1, 2], size)

    def test_windowed_overlaps_neighbors(self):
        self.assertEqual(windowed([1, 2, 3, 4], 3), [(1, 2, 3), (2, 3, 4)])

    def test_window_larger_than_input(self):
        self.assertEqual(windowed([1], 3), [])
        self.assertEqual(windowed([1], 3, fill=None), [(1, None, None)])

    def test_unique_iter_keeps_first_spelling(self):
        words = iter(["Pen", "BOOK", "pen", "Book"])
        self.assertEqual(list(unique_iter(words, key=str.lower)), ["Pen", "BOOK"])

    def test_remap_filters_nested_values_without_changing_input(self):
        data = {"items": [{"qty": 0, "note": None}]}
        result = remap(data, visit=lambda path, key, value: value is not None)
        self.assertEqual(result, {"items": [{"qty": 0}]})
        self.assertIn("note", data["items"][0])

    def test_remap_visit_error_propagates_or_preserves_invalid_item(self):
        def parse_int(path, key, value):
            return key, int(value)

        data = ["1", "invalid", "3"]
        with self.assertRaises(ValueError):
            remap(data, visit=parse_int)
        result = remap(data, visit=parse_int, reraise_visit=False)
        self.assertEqual(result, [1, "invalid", 3])

    def test_get_path_through_list_and_dict(self):
        data = {"items": [{"qty": 2}]}
        self.assertEqual(get_path(data, "items.0.qty"), 2)
        self.assertEqual(get_path(data, ("items", 1, "qty"), default=0), 0)

    def test_get_path_default_only_applies_to_missing_paths(self):
        data = {"item": None}
        self.assertIsNone(get_path(data, "item", default="missing"))
        self.assertEqual(get_path(data, "item.qty", default="missing"), "missing")
        self.assertIsNone(get_path(data, "other", default=None))

    def test_get_path_reports_failing_segment_and_cause(self):
        data = {"items": [{"qty": 2}]}
        for path, cause in [
            (("items", 0, "price"), KeyError),
            (("items", 1), IndexError),
            (("items", 0, "qty", "unit"), TypeError),
        ]:
            with self.subTest(path=path):
                with self.assertRaises(PathAccessError) as caught:
                    get_path(data, path)
                self.assertEqual(caught.exception.path, path)
                self.assertEqual(caught.exception.seg, path[-1])
                self.assertIsInstance(caught.exception.exc, cause)

    def test_backoff_caps_intervals(self):
        self.assertEqual(backoff(1, 5, count=5, factor=2), [1, 2, 4, 5, 5])

    def test_backoff_zero_start_and_extreme_factor(self):
        self.assertEqual(backoff(0, 10, count=4, factor=1e300), [0, 1, 10, 10])

    def test_backoff_rejects_invalid_parameters(self):
        for options in ({"factor": 0.5}, {"count": -1}, {"jitter": 1.1}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                backoff(1, 10, **options)


class PriorityQueueTests(unittest.TestCase):
    def test_removing_missing_task_preserves_queue(self):
        for queue_type in (HeapPriorityQueue, SortedPriorityQueue):
            with self.subTest(queue=queue_type.__name__):
                queue = queue_type()
                queue.add("pending")
                with self.assertRaises(KeyError):
                    queue.remove("missing")
                self.assertEqual(queue.pop(), "pending")

    def test_invalid_priority_update_preserves_original_order(self):
        for queue_type in (HeapPriorityQueue, SortedPriorityQueue):
            with self.subTest(queue=queue_type.__name__):
                queue = queue_type()
                queue.add("first", priority=2)
                queue.add("second", priority=1)
                with self.assertRaises(ValueError):
                    queue.add("first", priority="invalid")
                self.assertEqual([queue.pop(), queue.pop()], ["first", "second"])

    def test_empty_queue_with_and_without_default(self):
        for queue_type in (HeapPriorityQueue, SortedPriorityQueue):
            queue = queue_type()
            for read in (queue.peek, queue.pop):
                with self.subTest(queue=queue_type.__name__, method=read.__name__):
                    self.assertIsNone(read(default=None))
                    with self.assertRaises(IndexError):
                        read()

    def test_highest_priority_first_then_insertion_order(self):
        for queue_type in (HeapPriorityQueue, SortedPriorityQueue):
            with self.subTest(queue=queue_type.__name__):
                queue = queue_type()
                queue.add("first", priority=1)
                queue.add("second", priority=1)
                queue.add("urgent", priority=3)
                self.assertEqual(queue.peek(), "urgent")
                self.assertEqual([queue.pop() for _ in range(3)], ["urgent", "first", "second"])


class DataTests(unittest.TestCase):
    def test_json_lines_reports_or_skips_malformed_record(self):
        text = '{"qty": 1}\n{"qty": }\n{"qty": 2}\n'
        records = JSONLIterator(StringIO(text))
        self.assertEqual(next(records), {"qty": 1})
        with self.assertRaises(JSONDecodeError):
            next(records)
        valid = JSONLIterator(StringIO(text), ignore_errors=True)
        self.assertEqual(list(valid), [{"qty": 1}, {"qty": 2}])

    def test_json_lines_rejects_out_of_range_offsets(self):
        for offset in (-1.1, 1.1):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                JSONLIterator(StringIO("{}\n"), rel_seek=offset)

    def test_json_lines_empty_or_whitespace_only(self):
        for text in ("", "\n  \t\n"):
            with self.subTest(text=text):
                self.assertEqual(list(JSONLIterator(StringIO(text))), [])

    def test_json_lines_preserves_null_and_empty_values(self):
        stream = StringIO('null\n\n""\n[]\n{}')
        self.assertEqual(list(JSONLIterator(stream)), [None, "", [], {}])

    def test_json_lines_skips_blank_lines(self):
        stream = StringIO('{"qty": 2}\n\n{"qty": 1}\n')
        self.assertEqual(list(JSONLIterator(stream)), [{"qty": 2}, {"qty": 1}])

    def test_table_uses_requested_column_order(self):
        rows = [{"qty": 3, "sku": "PEN"}, {"qty": 1, "sku": "NOTE"}]
        table = Table.from_data(rows, headers=["sku", "qty"])
        self.assertEqual(table.headers, ["sku", "qty"])
        self.assertEqual(list(table), [["PEN", 3], ["NOTE", 1]])

    def test_empty_table_preserves_explicit_headers(self):
        table = Table.from_data([], headers=["sku", "qty"])
        self.assertEqual(len(table), 0)
        self.assertEqual(table.headers, ["sku", "qty"])
        self.assertEqual(table.to_text(with_headers=False), "")

    def test_table_rejects_invalid_html_orientation(self):
        table = Table([[1]], headers=["qty"])
        with self.assertRaises(ValueError):
            table.to_html(orientation="diagonal")


class Ex05ScheduleTests(unittest.TestCase):
    start = datetime(2026, 1, 1, 9)

    def test_example_schedule_preserves_tie_order_and_time_slots(self):
        schedule = ex05_compose.make_schedule(StringIO(ex05_compose.TASKS), self.start)
        slots = [(begin - self.start, end - self.start, task) for begin, end, task in schedule]
        self.assertEqual(slots, [
            (timedelta(0), timedelta(minutes=10), "处理退货"),
            (timedelta(minutes=10), timedelta(minutes=25), "核对库存"),
            (timedelta(minutes=25), timedelta(minutes=45), "补充货架"),
            (timedelta(minutes=45), timedelta(minutes=50), "整理单据"),
        ])

    def test_update_replaces_both_priority_and_duration(self):
        stream = StringIO("task,priority,minutes\nA,1,30\nB,2,5\nA,3,7\n")
        schedule = list(ex05_compose.make_schedule(stream, self.start))
        after_a = self.start + timedelta(minutes=7)
        self.assertEqual(schedule, [
            (self.start, after_a, "A"),
            (after_a, self.start + timedelta(minutes=12), "B"),
        ])

    def test_header_only_csv_has_no_tasks(self):
        stream = StringIO("task,priority,minutes\n")
        self.assertEqual(list(ex05_compose.make_schedule(stream, self.start)), [])

    def test_invalid_numeric_fields_raise_value_error(self):
        for row in ("A,high,10", "A,1,ten"):
            stream = StringIO(f"task,priority,minutes\n{row}\n")
            with self.subTest(row=row), self.assertRaises(ValueError):
                list(ex05_compose.make_schedule(stream, self.start))


class Ex06OptionsTests(unittest.TestCase):
    source = Path("exports") / "orders.tar.gz"

    def test_multidot_changes_suffix_position(self):
        default = augpath(self.source, suffix="_v2")
        compound = augpath(self.source, suffix="_v2", multidot=True)
        self.assertEqual(Path(default), Path("exports/orders.tar_v2.gz"))
        self.assertEqual(Path(compound), Path("exports/orders_v2.tar.gz"))

    def test_multidot_changes_which_extension_is_replaced(self):
        default = augpath(self.source, ext=".zip")
        compound = augpath(self.source, ext=".zip", multidot=True)
        self.assertEqual(Path(default), Path("exports/orders.tar.zip"))
        self.assertEqual(Path(compound), Path("exports/orders.zip"))

    def test_directory_prefix_and_suffix_preserve_compound_extension(self):
        backup = augpath(
            self.source, dpath="backup", prefix="daily_", suffix="_v2", multidot=True
        )
        self.assertEqual(Path(backup), Path("backup/daily_orders_v2.tar.gz"))

    def test_example_preview_shows_both_modes_and_backup(self):
        output = StringIO()
        with redirect_stdout(output):
            ex06_options.main()
        self.assertEqual(output.getvalue().splitlines(), [
            "原路径 exports/orders.tar.gz",
            "multidot=False  添加后缀 exports/orders.tar_v2.gz  替换扩展名 exports/orders.tar.zip",
            "multidot=True  添加后缀 exports/orders_v2.tar.gz  替换扩展名 exports/orders.zip",
            "组合选项 backup/daily_orders_v2.tar.gz",
        ])


if __name__ == "__main__":
    unittest.main()

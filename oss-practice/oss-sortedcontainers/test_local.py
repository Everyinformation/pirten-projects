"""使用本项目的源码测试 sortedcontainers 的核心 API、边界情况和错误路径。"""

import sys
import unittest
from pathlib import Path
from statistics import median
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))

from sortedcontainers import SortedDict, SortedKeyList, SortedList, SortedSet

# 示例会自行插入 src 路径，导入后恢复测试进程的搜索路径。
with patch.object(sys, 'path', [str(ROOT), *sys.path]):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class TestSortedList(unittest.TestCase):
    def test_add_and_update_keep_duplicates(self):
        numbers = SortedList([4, 1, 1])
        numbers.add(3)
        numbers.update([2, 1])
        self.assertEqual(list(numbers), [1, 1, 1, 2, 3, 4])
        self.assertEqual(numbers.count(1), 3)

    def test_indexing_and_slicing(self):
        numbers = SortedList([5, 1, 3, 4, 2])
        self.assertEqual(numbers[-1], 5)
        self.assertEqual(numbers[1:4], [2, 3, 4])
        self.assertEqual(list(numbers.islice(1, 4, reverse=True)), [4, 3, 2])

    def test_bisect_finds_duplicate_boundaries(self):
        numbers = SortedList([1, 2, 2, 2, 5])
        self.assertEqual(numbers.index(2), 1)
        self.assertEqual(numbers.bisect_left(2), 1)
        self.assertEqual(numbers.bisect_right(2), 4)
        self.assertEqual(numbers.bisect(3), 4)

    def test_irange_by_value(self):
        numbers = SortedList([10, 20, 30, 40, 50])
        self.assertEqual(list(numbers.irange(20, 40)), [20, 30, 40])
        result = numbers.irange(20, 40, inclusive=(False, True), reverse=True)
        self.assertEqual(list(result), [40, 30])

    def test_remove_one_occurrence_and_pop_by_position(self):
        numbers = SortedList([3, 2, 1, 2])
        numbers.remove(2)
        self.assertEqual(numbers.pop(0), 1)
        self.assertEqual(list(numbers), [2, 3])

    def test_empty_list(self):
        numbers = SortedList([])
        self.assertEqual(list(numbers.irange(1, 3)), [])
        self.assertEqual(numbers.bisect_left(1), 0)
        self.assertEqual(numbers.bisect_right(1), 0)
        with self.assertRaises(IndexError):
            numbers.pop()

    def test_none_cannot_be_compared_with_integers(self):
        numbers = SortedList([1, 2])
        with self.assertRaises(TypeError):
            numbers.add(None)
        self.assertEqual(list(numbers), [1, 2])

    def test_unbounded_ranges_with_large_integers(self):
        limit = 10**100
        numbers = SortedList([limit, 0, -limit])
        self.assertEqual(list(numbers.irange(None, 0)), [-limit, 0])
        self.assertEqual(list(numbers.irange(0, None)), [0, limit])
        self.assertEqual(list(numbers.irange(limit, -limit)), [])

    def test_equal_bounds_with_many_duplicates(self):
        numbers = SortedList([7] * 3000)
        self.assertEqual(numbers.bisect_left(7), 0)
        self.assertEqual(numbers.bisect_right(7), 3000)
        self.assertEqual(list(numbers.irange(7, 7)), [7] * 3000)
        self.assertEqual(list(numbers.irange(7, 7, inclusive=(True, False))), [])

    def test_update_rejects_non_iterable(self):
        numbers = SortedList([1, 3])
        with self.assertRaises(TypeError):
            numbers.update(2)
        self.assertEqual(list(numbers), [1, 3])

    def test_missing_value_lookup_and_removal(self):
        numbers = SortedList([1, 3])
        self.assertIsNone(numbers.discard(2))
        with self.assertRaises(ValueError):
            numbers.index(2)
        with self.assertRaises(ValueError):
            numbers.remove(2)
        self.assertEqual(list(numbers), [1, 3])

    def test_unsupported_list_mutations(self):
        numbers = SortedList([1, 3])
        with self.assertRaises(NotImplementedError):
            numbers[0] = 4
        for method, args in (
            (numbers.append, (2,)),
            (numbers.extend, ([2],)),
            (numbers.insert, (0, 2)),
            (numbers.reverse, ()),
        ):
            with self.subTest(method=method.__name__):
                self.assertRaises(NotImplementedError, method, *args)
        self.assertEqual(list(numbers), [1, 3])

    def test_delete_slice_rejects_zero_step(self):
        numbers = SortedList([1, 2, 3])
        with self.assertRaises(ValueError):
            del numbers[::0]
        self.assertEqual(list(numbers), [1, 2, 3])


class TestSortedKeyList(unittest.TestCase):
    def test_sorted_list_with_key_orders_by_length(self):
        words = SortedList(['tree', 'sun', 'a'], key=len)
        self.assertIsInstance(words, SortedKeyList)
        words.add('sky')
        self.assertEqual(list(words), ['a', 'sun', 'sky', 'tree'])

    def test_search_by_comparison_key(self):
        words = SortedKeyList(['tree', 'go', 'sun', 'sky', 'a'], key=len)
        self.assertEqual(words.bisect_key_left(3), 2)
        self.assertEqual(words.bisect_key_right(3), 4)
        result = words.irange_key(2, 4, inclusive=(True, False), reverse=True)
        self.assertEqual(list(result), ['sky', 'sun', 'go'])

    def test_custom_key_places_none_last(self):
        numbers = SortedKeyList([None, 2, 1], key=lambda n: (n is None, n))
        self.assertEqual(list(numbers), [1, 2, None])
        self.assertEqual(numbers.index(None), 2)

    def test_zero_length_key_and_open_upper_bound(self):
        words = SortedKeyList(['go', '', 'a', ''], key=len)
        self.assertEqual(list(words.irange_key(0, 0)), ['', ''])
        self.assertEqual(list(words.irange_key(1, None)), ['a', 'go'])

    def test_non_callable_key(self):
        with self.assertRaises(TypeError):
            SortedKeyList(['a', 'go'], key='len')

    def test_add_propagates_key_function_error(self):
        words = SortedKeyList(['a', 'go'], key=len)
        with self.assertRaises(TypeError):
            words.add(42)
        self.assertEqual(list(words), ['a', 'go'])

    def test_missing_value_with_matching_key(self):
        words = SortedKeyList(['sun', 'sky'], key=len)
        self.assertNotIn('sea', words)
        with self.assertRaises(ValueError):
            words.remove('sea')
        self.assertEqual(list(words), ['sun', 'sky'])


class TestSortedDict(unittest.TestCase):
    def test_insert_and_overwrite(self):
        prices = SortedDict({'c': 10, 'a': 30})
        prices['b'] = 20
        prices.update({'a': 35})
        self.assertEqual(list(prices), ['a', 'b', 'c'])
        self.assertEqual(prices['a'], 35)

    def test_views_follow_key_order_and_updates(self):
        prices = SortedDict({'c': 10, 'a': 30})
        keys, items, values = prices.keys(), prices.items(), prices.values()
        prices['b'] = 20
        self.assertEqual(keys[:], ['a', 'b', 'c'])
        self.assertEqual(items[1], ('b', 20))
        self.assertEqual(values[:], [30, 20, 10])

    def test_peek_and_pop_by_position(self):
        prices = SortedDict({'c': 10, 'a': 30, 'b': 20})
        self.assertEqual(prices.peekitem(0), ('a', 30))
        self.assertEqual(prices.popitem(0), ('a', 30))
        self.assertNotIn('a', prices)
        self.assertEqual(prices.popitem(), ('c', 10))
        self.assertEqual(list(prices.items()), [('b', 20)])

    def test_setdefault_groups_orders_by_deadline(self):
        queue = SortedDict()
        queue.setdefault(11, []).append('C03')
        queue.setdefault(10, []).append('B02')
        queue.setdefault(10, []).append('A01')
        self.assertEqual(queue.peekitem(0), (10, ['B02', 'A01']))
        self.assertEqual(list(queue.irange(maximum=10)), [10])

    def test_empty_dict_peek_and_pop(self):
        mapping = SortedDict()
        with self.assertRaises(IndexError):
            mapping.peekitem()
        with self.assertRaises(KeyError):
            mapping.popitem()

    def test_none_value_and_missing_key(self):
        mapping = SortedDict({'a': None})
        self.assertIsNone(mapping.setdefault('a', 1))
        self.assertIsNone(mapping.pop('a', 1))
        self.assertNotIn('a', mapping)
        self.assertIsNone(mapping.pop('a', None))
        with self.assertRaises(KeyError):
            mapping.pop('a')

    def test_out_of_range_pop_preserves_items(self):
        mapping = SortedDict({'a': 1})
        for index in (-2, 1):
            with self.subTest(index=index), self.assertRaises(IndexError):
                mapping.popitem(index)
        self.assertEqual(list(mapping.items()), [('a', 1)])

    def test_unhashable_or_incomparable_key(self):
        mapping = SortedDict({'a': 1})
        for key in (['b'], 2):
            with self.subTest(key=key), self.assertRaises(TypeError):
                mapping[key] = 2
        self.assertEqual(list(mapping.items()), [('a', 1)])

    def test_update_rejects_malformed_pair(self):
        mapping = SortedDict({'a': 1})
        with self.assertRaises(ValueError):
            mapping.update([('b', 2, 3)])
        self.assertEqual(list(mapping.items()), [('a', 1)])

    def test_missing_key_access_and_deletion(self):
        mapping = SortedDict({'a': 1})
        self.assertEqual(mapping.get('b', 0), 0)
        with self.assertRaises(KeyError):
            _ = mapping['b']
        with self.assertRaises(KeyError):
            del mapping['b']
        self.assertEqual(list(mapping.items()), [('a', 1)])


class TestSortedSet(unittest.TestCase):
    def test_add_and_update_keep_unique_values(self):
        numbers = SortedSet([4, 1, 1])
        numbers.add(2)
        numbers.update([3, 2])
        self.assertEqual(list(numbers), [1, 2, 3, 4])
        self.assertIn(3, numbers)
        self.assertEqual(numbers[-2:], [3, 4])

    def test_removals_update_membership_and_order(self):
        numbers = SortedSet([4, 1, 3, 2])
        numbers.discard(2)
        self.assertNotIn(2, numbers)
        self.assertEqual(numbers.pop(0), 1)
        self.assertNotIn(1, numbers)
        self.assertEqual(list(numbers), [3, 4])

    def test_set_operations_return_sorted_results(self):
        numbers = SortedSet([3, 1, 5])
        other = {2, 3, 5}
        self.assertEqual(list(numbers | other), [1, 2, 3, 5])
        self.assertEqual(list(numbers & other), [3, 5])
        self.assertEqual(list(numbers - other), [1])
        self.assertEqual(list(numbers ^ other), [1, 2])
        self.assertEqual(list(numbers), [1, 3, 5])

    def test_custom_order_and_range(self):
        numbers = SortedSet([1, 4, 2, 3], key=lambda n: -n)
        self.assertEqual(list(numbers), [4, 3, 2, 1])
        self.assertEqual(list(numbers.irange(3, 2)), [3, 2])

    def test_empty_set(self):
        numbers = SortedSet([])
        self.assertEqual(numbers[:], [])
        self.assertEqual(list(numbers.islice()), [])
        with self.assertRaises(IndexError):
            numbers.pop()

    def test_discard_and_remove_missing_value(self):
        numbers = SortedSet([1])
        numbers.discard(2)
        with self.assertRaises(KeyError):
            numbers.remove(2)
        self.assertEqual(list(numbers), [1])

    def test_infinite_endpoints_and_duplicate_values(self):
        inf = float('inf')
        numbers = SortedSet([inf, 0, -inf, inf])
        self.assertEqual(list(numbers), [-inf, 0, inf])
        finite = numbers.irange(-inf, inf, inclusive=(False, False))
        self.assertEqual(list(finite), [0])

    def test_add_rejects_unhashable_value(self):
        numbers = SortedSet([1, 2])
        with self.assertRaises(TypeError):
            numbers.add([3])
        self.assertEqual(list(numbers), [1, 2])

    def test_invalid_pop_index(self):
        numbers = SortedSet([1, 2])
        for index in (-3, 2):
            with self.subTest(index=index), self.assertRaises(IndexError):
                numbers.pop(index)
        self.assertEqual(list(numbers), [1, 2])


class TestEx05Compose(unittest.TestCase):
    def setUp(self):
        # 用原始读数直接切片，独立核对示例中逐步更新的窗口。
        readings = [20, 22, 20, 80, 21, 23, 24, 22, 19]
        self.windows = [readings[i - 5:i] for i in range(5, len(readings) + 1)]

    def test_rolling_medians(self):
        with patch('builtins.print') as output:
            ex05_compose.main()

        self.assertEqual(output.call_count, len(self.windows))
        for step, window in enumerate(self.windows, start=5):
            with self.subTest(step=step):
                line = output.call_args_list[step - 5].args[0]
                self.assertIn(str(window), line)
                self.assertTrue(line.endswith(f'中位数 {median(window)} ms'), line)

    def test_eviction_removes_only_one_copy(self):
        # 保留对真实 SortedList 的引用，每次输出时保存一份快照。
        ordered = SortedList()
        snapshots = []

        def record_window(line):
            snapshots.append(list(ordered))

        with patch.object(ex05_compose, 'SortedList', return_value=ordered):
            with patch('builtins.print', side_effect=record_window):
                ex05_compose.main()

        self.assertEqual(snapshots, [sorted(window) for window in self.windows])


class TestEx06Options(unittest.TestCase):
    def setUp(self):
        # 直接读取传给 print 的列表和元组，保留批次号和数量的类型。
        with patch('builtins.print') as output:
            ex06_options.main()
        self.keys, self.latest, self.removed, self.remaining = [
            call.args[1] for call in output.call_args_list
        ]

    def test_numeric_order_preserves_string_keys(self):
        self.assertEqual(self.keys, ['1', '2', '3', '10', '12'])

    def test_reverse_slice_returns_three_largest_batches(self):
        self.assertEqual(self.latest, ['12', '10', '3'])

    def test_pop_second_last_preserves_other_batches(self):
        self.assertEqual(self.removed, ('10', 40))
        self.assertEqual(self.remaining, ['1', '2', '3', '12'])


class TestEx07Unicode(unittest.TestCase):
    def test_chinese_range_endpoints_and_direction(self):
        # 两个端点都有重复值，开闭区间应排除或保留该端点的全部副本。
        teas = SortedList(['绿茶', '红茶拿铁', '红茶', '白茶', '绿茶', '红茶'])
        cases = [
            ((True, True), ['红茶', '红茶', '红茶拿铁', '绿茶', '绿茶']),
            ((True, False), ['红茶', '红茶', '红茶拿铁']),
            ((False, True), ['红茶拿铁', '绿茶', '绿茶']),
            ((False, False), ['红茶拿铁']),
        ]
        for inclusive, expected in cases:
            for reverse in (False, True):
                with self.subTest(inclusive=inclusive, reverse=reverse):
                    result = teas.irange(
                        '红茶', '绿茶', inclusive=inclusive, reverse=reverse
                    )
                    ordered = expected[::-1] if reverse else expected
                    self.assertEqual(list(result), ordered)

    def test_nfc_sort_key_vs_normalization_before_deduplication(self):
        cases = [
            ('组合重音', ['Café', 'Cafe\u0301'], ['Café']),
            ('韩文音节', ['가', '\u1100\u1161'], ['가']),
            ('中文重复值', ['茶', '山', '茶'], ['山', '茶']),
            ('全角与半角', ['Ａ', 'A'], ['A', 'Ａ']),
        ]
        for case, names, expected in cases:
            with self.subTest(case=case):
                by_key = SortedSet(names, key=ex07_unicode.nfc)
                normalized = SortedSet(ex07_unicode.nfc(name) for name in names)
                # 排序键相等的元素之间不要求固定次序。
                self.assertCountEqual(by_key, set(names))
                self.assertEqual(list(normalized), expected)


if __name__ == '__main__':
    unittest.main()

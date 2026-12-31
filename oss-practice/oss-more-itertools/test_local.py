"""more_itertools 基本用法与核心 API 的本地测试。"""

import sys
import unittest
from itertools import count
from pathlib import Path
from unittest.mock import call, patch

# 优先导入与本文件同目录的源码包。
sys.path.insert(0, str(Path(__file__).resolve().parent))
import more_itertools as mi
from examples_local import ex05_compose, ex06_options


class GroupingTests(unittest.TestCase):
    def test_chunked_keeps_short_batch(self):
        batches = mi.chunked(iter([10, 12, 15, 14, 16]), 3)
        self.assertEqual(list(batches), [[10, 12, 15], [14, 16]])

    def test_chunked_strict_empty_input(self):
        self.assertEqual(list(mi.chunked([], 3, strict=True)), [])

    def test_chunked_strict_rejects_short_batch_when_read(self):
        batches = mi.chunked(range(5), 3, strict=True)
        self.assertEqual(next(batches), [0, 1, 2])
        with self.assertRaises(ValueError):
            next(batches)

    def test_flatten_removes_one_level(self):
        nested = [[1, 2], [], [3, [4, 5]]]
        self.assertEqual(list(mi.flatten(nested)), [1, 2, 3, [4, 5]])

    def test_partition_by_condition(self):
        below, high = mi.partition(lambda t: t >= 30, [28, 30, 31, 29])
        self.assertEqual(list(below), [28, 29])
        self.assertEqual(list(high), [30, 31])

    def test_partition_none_predicate_uses_truth_values(self):
        false_items, true_items = mi.partition(None, [None, 1, '', 0, '0'])
        self.assertEqual(list(true_items), [1, '0'])
        self.assertEqual(list(false_items), [None, '', 0])


class WindowTests(unittest.TestCase):
    def test_windowed_overlaps_by_default(self):
        windows = mi.windowed([10, 12, 15, 14, 16], 3)
        self.assertEqual(
            list(windows), [(10, 12, 15), (12, 15, 14), (15, 14, 16)]
        )

    def test_windowed_step_and_fillvalue(self):
        windows = mi.windowed(range(5), 4, step=2, fillvalue='-')
        self.assertEqual(list(windows), [(0, 1, 2, 3), (2, 3, 4, '-')])

    def test_windowed_empty_input(self):
        self.assertEqual(list(mi.windowed([], 3, fillvalue='-')), [])

    def test_windowed_distinguishes_none_from_padding(self):
        windows = mi.windowed([10, None], 3, fillvalue='-')
        self.assertEqual(list(windows), [(10, None, '-')])

    def test_windowed_step_larger_than_width(self):
        windows = mi.windowed(range(7), 2, step=3)
        self.assertEqual(list(windows), [(0, 1), (3, 4), (6, None)])

    def test_windowed_rejects_nonpositive_width_or_step(self):
        for width, step in [(0, 1), (-1, 1), (2, 0), (2, -1)]:
            with self.subTest(width=width, step=step):
                with self.assertRaises(ValueError):
                    list(mi.windowed(range(3), width, step=step))

    def test_sliding_window_requires_full_window(self):
        self.assertEqual(list(mi.sliding_window([30, 31], 3)), [])
        self.assertEqual(list(mi.windowed([30, 31], 3)), [(30, 31, None)])

    def test_sliding_window_matches_contiguous_slices(self):
        # 每种窗口宽度都检查输入不足、刚好一窗和多窗重叠。
        for width in (1, 2, 3, 20, 21):
            for size in (width - 1, width, width + 2):
                with self.subTest(width=width, size=size):
                    data = tuple(range(size))
                    expected = [
                        data[i : i + width] for i in range(size - width + 1)
                    ]
                    windows = mi.sliding_window(iter(data), width)
                    self.assertEqual(list(windows), expected)


class IteratorTests(unittest.TestCase):
    def test_take_limits_infinite_input(self):
        batches = mi.chunked(count(1), 2)
        self.assertEqual(mi.take(3, batches), [[1, 2], [3, 4], [5, 6]])

    def test_take_zero_leaves_iterator_untouched(self):
        items = iter([10, 12])
        self.assertEqual(mi.take(0, items), [])
        self.assertEqual(next(items), 10)

    def test_spy_replays_previewed_items(self):
        head, items = mi.spy(iter('ABC'), 2)
        self.assertEqual(head, ['A', 'B'])
        self.assertEqual(list(items), ['A', 'B', 'C'])

    def test_spy_large_preview_of_short_iterator(self):
        head, items = mi.spy(iter([10, 12]), n=1_000_000)
        self.assertEqual(head, [10, 12])
        self.assertEqual(list(items), [10, 12])

    def test_peekable_preserves_next_item(self):
        items = mi.peekable([10, 12])
        self.assertEqual(items.peek(), 10)
        self.assertEqual(next(items), 10)
        self.assertEqual(items.peek(), 12)

    def test_peekable_distinguishes_none_from_exhaustion(self):
        items = mi.peekable([None])
        self.assertIsNone(items.peek(default='empty'))
        self.assertIsNone(next(items))
        self.assertEqual(items.peek(default='empty'), 'empty')
        with self.assertRaises(StopIteration):
            items.peek()

    def test_unique_everseen_preserves_first_spelling(self):
        items = mi.unique_everseen(['B', 'a', 'b', 'A'], key=str.casefold)
        self.assertEqual(list(items), ['B', 'a'])


class ErrorPathTests(unittest.TestCase):
    def test_chunked_rejects_invalid_batch_sizes(self):
        for size, strict in [(-1, False), (None, True)]:
            with self.subTest(size=size, strict=strict):
                with self.assertRaises(ValueError):
                    mi.chunked(range(3), size, strict=strict)

    def test_flatten_fails_when_reaching_noniterable(self):
        items = mi.flatten([[10, 12], None, [15]])
        self.assertEqual(mi.take(2, items), [10, 12])
        with self.assertRaises(TypeError):
            next(items)

    def test_unique_everseen_rejects_unhashable_items(self):
        with self.assertRaises(TypeError):
            list(mi.unique_everseen([[10, 12], [10, 12]]))

    def test_first_requires_default_for_empty_input(self):
        with self.assertRaises(ValueError):
            mi.first([])
        self.assertIsNone(mi.first([], default=None))

    def test_one_stops_after_detecting_second_item(self):
        items = iter([10, 12, 15])
        with self.assertRaises(ValueError):
            mi.one(items)
        self.assertEqual(next(items), 15)

    def test_extract_rejects_negative_index(self):
        with self.assertRaises(ValueError):
            list(mi.extract([10, 12], [-1]))

    def test_extract_raises_when_index_exceeds_input(self):
        items = mi.extract([10, 12], [0, 2])
        self.assertEqual(next(items), 10)
        with self.assertRaises(IndexError):
            next(items)

    def test_map_except_skips_only_specified_errors(self):
        readings = mi.map_except(int, ['10', 'N/A', '12', None], ValueError)
        self.assertEqual(mi.take(2, readings), [10, 12])
        with self.assertRaises(TypeError):
            next(readings)


class ExampleTests(unittest.TestCase):
    def run_example(self, main):
        # 隔离示例对搜索路径的修改，保留打印前的原始参数供断言。
        with (
            patch.object(sys, 'path', sys.path.copy()),
            patch('builtins.print') as output,
        ):
            main()
        return output.call_args_list

    def test_ex05_averages_interleaved_readings(self):
        self.assertEqual(
            self.run_example(ex05_compose.main),
            [call('机房 A 平均温度 29.5 °C'), call('机房 B 平均温度 25.5 °C')],
        )

    def test_ex05_sorts_rooms_with_different_sample_counts(self):
        readings = (
            'time,room,temp_c\n'
            '09:00,B,27.5\n'
            '09:01,A,21.5\n'
            '09:02,B,28.5\n'
        )
        with patch.object(ex05_compose, 'READINGS', readings):
            output = self.run_example(ex05_compose.main)
        self.assertEqual(
            output,
            [call('机房 A 平均温度 21.5 °C'), call('机房 B 平均温度 28.0 °C')],
        )

    def test_ex06_utf8_size(self):
        self.assertEqual(ex06_options.utf8_size('OK'), 2)
        self.assertEqual(ex06_options.utf8_size('高温'), 6)

    def test_ex06_character_byte_and_count_limits(self):
        by_chars, by_bytes, by_count = self.run_example(ex06_options.main)[:3]
        self.assertEqual(
            by_chars.args[1], [('OK', 'OK', 'OK', '高温'), ('恢复',)]
        )
        self.assertEqual(
            by_bytes.args[1], [('OK', 'OK', 'OK'), ('高温',), ('恢复',)]
        )
        self.assertEqual(
            by_count.args[1], [('OK', 'OK'), ('OK', '高温'), ('恢复',)]
        )

    def test_ex06_oversized_message(self):
        strict, relaxed = self.run_example(ex06_options.main)[3:]
        self.assertEqual(strict.args[:2], ('strict=True', 'ValueError'))
        self.assertEqual(
            relaxed, call('strict=False', [('机房高温',), ('恢复',)])
        )


if __name__ == '__main__':
    unittest.main()

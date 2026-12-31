# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.

"""用标准库 unittest 验证本地 bidict 的基本用法和核心 API。"""

import csv
import sys
import unittest
from collections.abc import Iterator
from contextlib import redirect_stdout
from io import StringIO
from itertools import product
from pathlib import Path
from unittest.mock import call
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bidict import DROP_NEW
from bidict import DROP_OLD
from bidict import RAISE
from bidict import KeyAndValueDuplicationError
from bidict import KeyDuplicationError
from bidict import OnDup
from bidict import OrderedBidict
from bidict import ValueDuplicationError
from bidict import bidict
from bidict import frozenbidict
from bidict import inverted
from examples_local import ex05_compose
from examples_local import ex06_options


class TestBasicUsage(unittest.TestCase):
    def test_lookup_in_both_directions(self) -> None:
        elements = bidict({'H': 'hydrogen'}, He='helium')
        self.assertEqual(len(elements), 2)
        self.assertEqual(elements['H'], 'hydrogen')
        self.assertEqual(elements.inverse['helium'], 'He')
        self.assertIs(elements.inv, elements.inverse)
        self.assertIs(elements.inverse.inverse, elements)

    def test_missing_keys(self) -> None:
        elements: bidict[str, str] = bidict()
        self.assertEqual(elements.get('H', 'unknown'), 'unknown')
        with self.assertRaises(KeyError):
            elements.inverse['hydrogen']

    def test_writes_are_visible_in_both_directions(self) -> None:
        b = bidict({'a': 1})
        inverse = b.inverse
        b['a'] = 2
        self.assertEqual(inverse, {2: 'a'})
        inverse[3] = 'b'
        self.assertEqual(b, {'a': 2, 'b': 3})

    def test_delete_pop_and_clear(self) -> None:
        b = bidict(a=1, b=2, c=3)
        inverse = b.inverse
        del b['a']
        self.assertNotIn(1, inverse)
        self.assertEqual(inverse.pop(2), 'b')
        self.assertEqual(b, {'c': 3})
        b.clear()
        self.assertFalse(b)
        self.assertFalse(inverse)

    def test_views_follow_updates(self) -> None:
        b = bidict(a=1, b=2)
        keys, values, items = b.keys(), b.values(), b.items()
        b.update(a=3, c=4)
        self.assertEqual(list(keys), ['a', 'b', 'c'])
        self.assertEqual(list(values), [3, 2, 4])
        self.assertEqual(list(items), list(zip(keys, values)))
        self.assertEqual(values & {1, 2}, {2})

    def test_copy_is_independent(self) -> None:
        original = bidict(a=1)
        copied = original.copy()
        copied['a'] = 2
        self.assertEqual(original.inverse, {1: 'a'})
        self.assertEqual(copied.inverse, {2: 'a'})

    def test_union_preserves_original(self) -> None:
        original = bidict(a=1)
        merged = original | {'b': 2}
        self.assertEqual(original, {'a': 1})
        self.assertEqual(merged.inverse, {1: 'a', 2: 'b'})


class TestDuplication(unittest.TestCase):
    def test_put_accepts_same_pair_but_rejects_new_value(self) -> None:
        b = bidict(a=1)
        b.put('a', 1)
        with self.assertRaises(KeyDuplicationError):
            b.put('a', 2)
        self.assertEqual(b, {'a': 1})

    def test_assignment_rejects_duplicate_value(self) -> None:
        b = bidict(a=1)
        with self.assertRaises(ValueDuplicationError):
            b['b'] = 1
        self.assertEqual(b, {'a': 1})
        self.assertEqual(b.inverse[1], 'a')

    def test_key_and_value_conflict_across_two_pairs(self) -> None:
        b = bidict(a=1, b=2)
        with self.assertRaises(KeyAndValueDuplicationError):
            b['a'] = 2
        self.assertEqual(b, {'a': 1, 'b': 2})

    def test_putall_with_custom_policy(self) -> None:
        b = bidict(a=1)
        b.putall([('a', 2), ('b', 2), ('c', 3)], on_dup=OnDup(key=DROP_OLD, val=DROP_NEW))
        self.assertEqual(b, {'a': 2, 'c': 3})
        self.assertEqual(b.inverse, {2: 'a', 3: 'c'})

    def test_failed_update_rolls_back_both_directions(self) -> None:
        b = bidict(a=1, b=2)
        inverse = b.inverse
        with self.assertRaises(ValueDuplicationError):
            b.update([('a', 3), ('c', 4), ('d', 2)])
        self.assertEqual(b, {'a': 1, 'b': 2})
        self.assertEqual(inverse, {1: 'a', 2: 'b'})

    def test_forceput_replaces_both_conflicting_pairs(self) -> None:
        b = bidict(a=1, b=2)
        b.forceput('a', 2)
        self.assertEqual(b, {'a': 2})
        self.assertEqual(b.inverse, {2: 'a'})

    def test_forceupdate_reassigns_values(self) -> None:
        b = bidict(a=1, b=2)
        b.forceupdate({'c': 1, 'd': 2})
        self.assertEqual(b, {'c': 1, 'd': 2})
        self.assertEqual(b.inverse, {1: 'c', 2: 'd'})


class TestPutPolicies(unittest.TestCase):
    def test_drop_old_or_new(self) -> None:
        original = {'a': 1, 'b': 2}
        cases = [
            (('a', 3), OnDup(key=DROP_OLD, val=RAISE), {'a': 3, 'b': 2}),
            (('a', 3), OnDup(key=DROP_NEW, val=RAISE), original),
            (('c', 2), OnDup(key=RAISE, val=DROP_OLD), {'a': 1, 'c': 2}),
            (('c', 2), OnDup(key=RAISE, val=DROP_NEW), original),
            # 键和值分别命中两条旧记录时，按 val 策略处理。
            (('a', 2), OnDup(key=RAISE, val=DROP_OLD), {'a': 2}),
            (('a', 2), OnDup(key=RAISE, val=DROP_NEW), original),
        ]
        for cls, (pair, policy, expected) in product((bidict, OrderedBidict), cases):
            with self.subTest(mapping=cls.__name__, pair=pair, policy=policy):
                b = cls(original)
                inverse = b.inverse
                b.put(*pair, on_dup=policy)
                self.assertEqual(b, expected)
                self.assertEqual(inverse, {value: key for key, value in expected.items()})

    def test_raise_preserves_both_directions(self) -> None:
        cases = [
            (('a', 3), OnDup(key=RAISE, val=DROP_OLD), KeyDuplicationError),
            (('c', 2), OnDup(key=DROP_OLD, val=RAISE), ValueDuplicationError),
            (('a', 2), OnDup(key=DROP_NEW, val=RAISE), KeyAndValueDuplicationError),
        ]
        for cls, (pair, policy, error) in product((bidict, OrderedBidict), cases):
            with self.subTest(mapping=cls.__name__, pair=pair, policy=policy):
                b = cls({'a': 1, 'b': 2})
                inverse = b.inverse
                with self.assertRaises(error) as caught:
                    b.put(*pair, on_dup=policy)
                self.assertIs(type(caught.exception), error)
                self.assertEqual(b, {'a': 1, 'b': 2})
                self.assertEqual(inverse, {1: 'a', 2: 'b'})


class TestEdgeCases(unittest.TestCase):
    def test_empty_input_and_removal(self) -> None:
        b: bidict[str, int] = bidict([])
        self.assertFalse(b)
        self.assertFalse(b.inverse)
        self.assertIsNone(b.pop('missing', None))
        with self.assertRaises(KeyError):
            b.pop('missing')
        with self.assertRaises(KeyError):
            b.popitem()

    def test_empty_updates_preserve_existing_items(self) -> None:
        b = bidict(a=1)
        b.update({})
        b.putall(iter(()))
        self.assertEqual(b, {'a': 1})
        self.assertEqual(b.inverse, {1: 'a'})

    def test_none_and_empty_string_as_keys_and_values(self) -> None:
        b: bidict[str | None, str | None] = bidict({None: '', '': None})
        self.assertEqual(b[None], '')
        self.assertIsNone(b[''])
        self.assertEqual(b.inverse[None], '')
        self.assertIsNone(b.inverse[''])
        self.assertIsNone(b.pop(''))
        self.assertNotIn(None, b.inverse)
        self.assertIn(None, b)

    def test_none_value_is_subject_to_uniqueness(self) -> None:
        b: bidict[str, int | None] = bidict({'a': None})
        with self.assertRaises(ValueDuplicationError):
            b['b'] = None
        self.assertEqual(b.inverse[None], 'a')
        b['a'] = 0
        self.assertEqual(b.inverse, {0: 'a'})

    def test_large_positive_and_negative_integers(self) -> None:
        large = 1 << 4096
        b = bidict({'low': -large, 'high': large})
        self.assertEqual(b['low'], -large)
        self.assertEqual(b.inverse[large], 'high')
        self.assertEqual(b.inverse.pop(-large), 'low')
        self.assertEqual(b, {'high': large})

    def test_positive_and_negative_infinity_are_distinct(self) -> None:
        b = bidict({'low': float('-inf'), 'high': float('inf')})
        self.assertEqual(b.inverse[float('-inf')], 'low')
        self.assertEqual(b.inverse[float('inf')], 'high')

    def test_false_and_zero_collide_as_values(self) -> None:
        b = bidict({'zero': 0})
        with self.assertRaises(ValueDuplicationError):
            b['false'] = False
        self.assertEqual(b, {'zero': 0})
        self.assertEqual(b.inverse[False], 'zero')

    def test_unhashable_key_or_value_rolls_back_batch(self) -> None:
        for pair in [([], 3), ('c', {})]:
            with self.subTest(pair=pair):
                b: bidict[object, object] = bidict({'a': 1})
                with self.assertRaises(TypeError):
                    b.putall([('b', 2), pair])
                self.assertEqual(b, {'a': 1})
                self.assertEqual(b.inverse, {1: 'a'})


class TestErrorPaths(unittest.TestCase):
    def test_constructor_rejects_non_iterable_input(self) -> None:
        for invalid in (None, 0, 42):
            with self.subTest(invalid=invalid), self.assertRaises(TypeError):
                bidict(invalid)

    def test_constructor_rejects_duplicate_value_across_inputs(self) -> None:
        with self.assertRaises(ValueDuplicationError):
            bidict({'a': 1}, b=1)

    def test_malformed_pair_rolls_back_update(self) -> None:
        for invalid in [(), ('c',), ('c', 3, 4)]:
            with self.subTest(invalid=invalid):
                b = bidict(a=1)
                inverse = b.inverse
                with self.assertRaises(ValueError):
                    b.update([('a', 2), invalid])
                self.assertEqual(b, {'a': 1})
                self.assertEqual(inverse, {1: 'a'})

    def test_non_iterable_item_rolls_back_putall(self) -> None:
        b = bidict(a=1)
        with self.assertRaises(TypeError):
            b.putall([('b', 2), None])
        self.assertEqual(b, {'a': 1})
        self.assertEqual(b.inverse, {1: 'a'})

    def test_forceupdate_restores_order_and_propagates_iterator_error(self) -> None:
        error = RuntimeError('输入中断')

        def broken_items() -> Iterator[tuple[str, int]]:
            yield 'a', 2  # 暂时合并两条旧记录，随后中断输入。
            raise error

        b = OrderedBidict(a=1, b=2, c=3)
        with self.assertRaises(RuntimeError) as caught:
            b.forceupdate(broken_items())
        self.assertIs(caught.exception, error)
        self.assertEqual(list(b.items()), [('a', 1), ('b', 2), ('c', 3)])
        self.assertEqual(list(b.inverse.items()), [(1, 'a'), (2, 'b'), (3, 'c')])

    def test_setdefault_rejects_value_already_in_use(self) -> None:
        b = bidict(a=1)
        with self.assertRaises(ValueDuplicationError):
            b.setdefault('b', 1)
        self.assertEqual(b, {'a': 1})
        self.assertEqual(b.inverse, {1: 'a'})

    def test_missing_inverse_key_raises_or_returns_default(self) -> None:
        b = bidict(a=1)
        with self.assertRaises(KeyError):
            del b.inverse[2]
        fallback = object()
        self.assertIs(b.inverse.pop(2, fallback), fallback)
        self.assertEqual(b, {'a': 1})
        self.assertEqual(b.inverse, {1: 'a'})

    def test_move_missing_key_preserves_order(self) -> None:
        b = OrderedBidict(a=1, b=2)
        with self.assertRaises(KeyError):
            b.move_to_end('missing')
        self.assertEqual(list(b.items()), [('a', 1), ('b', 2)])
        self.assertEqual(list(b.inverse.items()), [(1, 'a'), (2, 'b')])


class TestOtherAPIs(unittest.TestCase):
    def test_frozenbidict_is_immutable_and_hashable(self) -> None:
        frozen = frozenbidict(a=1, b=2)
        lookup = {frozen: 'found'}
        self.assertEqual(lookup[frozenbidict(b=2, a=1)], 'found')
        self.assertEqual(frozen.inverse[2], 'b')
        with self.assertRaises(TypeError):
            frozen['a'] = 3

    def test_ordered_bidict_shares_order_with_inverse(self) -> None:
        b = OrderedBidict(a=1, b=2, c=3)
        b.move_to_end('a')
        self.assertEqual(list(b), ['b', 'c', 'a'])
        self.assertEqual(list(b.inverse), [2, 3, 1])
        self.assertEqual(b.popitem(last=False), ('b', 2))
        self.assertNotIn(2, b.inverse)

    def test_order_sensitive_comparison(self) -> None:
        first = OrderedBidict(a=1, b=2)
        second = OrderedBidict(b=2, a=1)
        self.assertEqual(first, second)
        self.assertFalse(first.equals_order_sensitive(second))
        second.move_to_end('b')
        self.assertTrue(first.equals_order_sensitive(second))

    def test_inverted_accepts_pairs_and_mappings(self) -> None:
        pairs = [('a', 1), ('b', 2)]
        expected = [(1, 'a'), (2, 'b')]
        self.assertEqual(list(inverted(pairs)), expected)
        self.assertEqual(list(inverted(dict(pairs))), expected)
        self.assertEqual(list(inverted(bidict(pairs))), expected)


class TestStationCSVExample(unittest.TestCase):
    def test_ex05_bidirectional_lookups(self) -> None:
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        lines = output.getvalue().splitlines()
        self.assertIn('按编号查询 S02 → 星河湾', lines)
        self.assertIn('按站名查询 月光桥 → S03', lines)

    def test_ex05_reverse_csv_preserves_quoted_station_name(self) -> None:
        source = ex05_compose.STATIONS_CSV + 'S04,"南站,东门"\n'
        with patch.object(ex05_compose, 'STATIONS_CSV', source), redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        exported = output.getvalue().partition('反向索引 CSV\n')[2]
        self.assertEqual(
            list(csv.reader(StringIO(exported))),
            [['站名', '站点编号'], ['云杉路', 'S01'], ['星河湾', 'S02'], ['月光桥', 'S03'], ['南站,东门', 'S04']],
        )

    def test_ex05_rejects_conflicting_codes_and_names(self) -> None:
        for row, error in [('S01,南站', KeyDuplicationError), ('S04,云杉路', ValueDuplicationError)]:
            with self.subTest(row=row):
                source = ex05_compose.STATIONS_CSV + row + '\n'
                with patch.object(ex05_compose, 'STATIONS_CSV', source), self.assertRaises(error):
                    ex05_compose.main()


class TestPrintQueueExample(unittest.TestCase):
    def test_ex06_prioritize_by_document_name(self) -> None:
        with patch.object(ex06_options, 'print') as report:
            ex06_options.main()
        report.assert_has_calls(
            [
                call('初始队列', [('J01', '封面'), ('J02', '目录'), ('J03', '校样')]),
                call('校样加急后', [('J03', '校样'), ('J01', '封面'), ('J02', '目录')]),
            ]
        )

    def test_ex06_pop_front_then_back(self) -> None:
        with patch.object(ex06_options, 'print') as report:
            ex06_options.main()
        report.assert_has_calls(
            [
                call('从队首取出打印', ('J03', '校样')),
                call('默认从队尾撤回', ('J02', '目录')),
                call('剩余队列', [('J01', '封面')]),
            ]
        )


if __name__ == '__main__':
    unittest.main()

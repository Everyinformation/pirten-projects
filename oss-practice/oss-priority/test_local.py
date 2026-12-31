"""从当前项目的 src 目录加载 priority，测试基本调度和核心 API。"""

import sys
import unittest
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from itertools import islice
from pathlib import Path
from unittest.mock import patch

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
import priority

# 示例导入时也会修改 sys.path，将这些改动限制在导入期间。
with patch.object(sys, "path", [str(PROJECT_ROOT), *sys.path]):
    from examples_local import ex05_compose, ex06_options, ex07_unicode


class PriorityTreeTests(unittest.TestCase):
    def setUp(self):
        self.tree = priority.PriorityTree()

    def test_single_stream_iterator(self):
        self.tree.insert_stream(1)
        self.assertIs(iter(self.tree), self.tree)
        self.assertEqual(next(self.tree), 1)
        self.assertEqual(self.tree.next(), 1)

    def test_equal_weights_alternate(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3)
        self.assertEqual(list(islice(self.tree, 6)), [1, 3, 1, 3, 1, 3])

    def test_weighted_siblings(self):
        self.tree.insert_stream(1, weight=32)
        self.tree.insert_stream(3, weight=16)
        self.assertCountEqual(islice(self.tree, 30), [1] * 20 + [3] * 10)

    def test_weight_ratios_over_multiple_cycles(self):
        cases = (
            {1: 1, 3: 1, 5: 1},
            {1: 3, 3: 5, 5: 7},
            {1: 17, 3: 11, 5: 2},
            {1: 127, 3: 128},
            {1: 256, 3: 1},
        )
        for weights in cases:
            with self.subTest(weights=weights):
                tree = priority.PriorityTree()
                for stream_id, weight in weights.items():
                    tree.insert_stream(stream_id, weight=weight)

                # 每轮的调度次数等于权重之和。连续检查多轮，验证余数处理。
                cycle_size = sum(weights.values())
                for cycle in range(1, 11):
                    counts = Counter(islice(tree, cycle_size))
                    self.assertEqual(counts, weights, msg=f"第 {cycle} 轮")

    def test_parent_precedes_child_until_blocked(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3, depends_on=1, weight=32)
        self.assertEqual(list(islice(self.tree, 3)), [1, 1, 1])
        self.tree.block(1)
        self.assertEqual(next(self.tree), 3)
        self.tree.unblock(1)
        self.assertEqual(next(self.tree), 1)

    def test_repeated_block_and_unblock(self):
        self.tree.insert_stream(1)
        self.tree.block(1)
        self.tree.block(1)
        with self.assertRaises(priority.DeadlockError):
            next(self.tree)
        self.tree.unblock(1)
        self.tree.unblock(1)
        self.assertEqual(next(self.tree), 1)

    def test_missing_parent_starts_blocked(self):
        self.tree.insert_stream(3, depends_on=1)
        self.assertEqual(next(self.tree), 3)
        self.tree.unblock(1)
        self.assertEqual(next(self.tree), 1)

    def test_exclusive_insert_adopts_existing_children(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3)
        self.tree.insert_stream(5, exclusive=True)
        self.assertEqual(list(islice(self.tree, 3)), [5, 5, 5])
        self.tree.block(5)
        self.assertCountEqual(islice(self.tree, 2), [1, 3])

    def test_reprioritize_changes_parent(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3)
        self.tree.reprioritize(1, depends_on=3)
        self.assertEqual(list(islice(self.tree, 3)), [3, 3, 3])
        self.tree.block(3)
        self.assertEqual(next(self.tree), 1)

    def test_reprioritize_changes_weight(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3)
        self.tree.reprioritize(3, weight=32)
        self.assertCountEqual(islice(self.tree, 30), [1] * 10 + [3] * 20)

    def test_remove_parent_keeps_children_schedulable(self):
        self.tree.insert_stream(1)
        self.tree.insert_stream(3, depends_on=1)
        self.tree.insert_stream(5, depends_on=1)
        self.tree.remove_stream(1)
        self.assertCountEqual(islice(self.tree, 4), [3, 5, 3, 5])


class PriorityTreeBoundaryTests(unittest.TestCase):
    def test_empty_tree_recovers_after_insertion(self):
        tree = priority.PriorityTree()
        with self.assertRaises(priority.DeadlockError):
            next(tree)
        tree.insert_stream(1)
        self.assertEqual(next(tree), 1)
        tree.remove_stream(1)
        with self.assertRaises(priority.DeadlockError):
            next(tree)

    def test_none_dependency_moves_child_to_root(self):
        tree = priority.PriorityTree()
        tree.insert_stream(1, depends_on=None)
        tree.insert_stream(3, depends_on=1)
        self.assertEqual(list(islice(tree, 2)), [1, 1])
        tree.reprioritize(3, depends_on=None)
        self.assertCountEqual(islice(tree, 2), [1, 3])

    def test_minimum_and_maximum_weights(self):
        tree = priority.PriorityTree()
        tree.insert_stream(1, weight=1)
        tree.insert_stream(3, weight=256)
        self.assertCountEqual(islice(tree, 257), [1] + [3] * 256)

    def test_invalid_weights_leave_tree_empty(self):
        for weight in (None, 1.5, 0, 257):
            with self.subTest(weight=weight):
                tree = priority.PriorityTree()
                with self.assertRaises(priority.BadWeightError):
                    tree.insert_stream(1, weight=weight)
                with self.assertRaises(priority.DeadlockError):
                    next(tree)

    def test_nonpositive_capacity(self):
        for limit in (0, -1):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    priority.PriorityTree(maximum_streams=limit)

    def test_none_capacity(self):
        with self.assertRaises(TypeError):
            priority.PriorityTree(maximum_streams=None)

    def test_minimum_capacity_only_fits_root(self):
        tree = priority.PriorityTree(maximum_streams=1)
        with self.assertRaises(priority.TooManyStreamsError):
            tree.insert_stream(1)

    def test_removal_frees_capacity_but_blocking_does_not(self):
        tree = priority.PriorityTree(maximum_streams=2)
        tree.insert_stream(1)
        tree.block(1)
        with self.assertRaises(priority.TooManyStreamsError):
            tree.insert_stream(3)
        tree.remove_stream(1)
        tree.insert_stream(3)
        self.assertEqual(next(tree), 3)

    def test_reserved_stream_zero(self):
        tree = priority.PriorityTree()
        for operation in (tree.block, tree.unblock, tree.remove_stream, tree.reprioritize):
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(priority.PseudoStreamError):
                    operation(0)


class PriorityTreeErrorTests(unittest.TestCase):
    def test_duplicate_insert_preserves_original_stream(self):
        tree = priority.PriorityTree()
        tree.insert_stream(1)
        tree.insert_stream(3, depends_on=1)
        with self.assertRaises(priority.DuplicateStreamError):
            tree.insert_stream(3, exclusive=True)
        self.assertEqual(list(islice(tree, 3)), [1, 1, 1])
        tree.block(1)
        self.assertEqual(next(tree), 3)

    def test_insert_rejects_self_dependency(self):
        tree = priority.PriorityTree()
        with self.assertRaises(priority.PriorityLoop):
            tree.insert_stream(1, depends_on=1)
        tree.insert_stream(1)
        self.assertEqual(next(tree), 1)

    def test_reprioritize_rejects_self_dependency(self):
        tree = priority.PriorityTree()
        tree.insert_stream(1)
        tree.insert_stream(3, depends_on=1)
        with self.assertRaises(priority.PriorityLoop):
            tree.reprioritize(3, depends_on=3)
        self.assertEqual(list(islice(tree, 2)), [1, 1])
        tree.block(1)
        self.assertEqual(next(tree), 3)

    def test_operations_on_missing_stream(self):
        for name in ("block", "unblock", "remove_stream", "reprioritize"):
            with self.subTest(operation=name):
                tree = priority.PriorityTree()
                tree.insert_stream(1)
                with self.assertRaises(priority.MissingStreamError):
                    getattr(tree, name)(3)
                self.assertEqual(next(tree), 1)

    def test_second_removal_rejects_deleted_stream(self):
        tree = priority.PriorityTree()
        tree.insert_stream(1)
        tree.insert_stream(3, depends_on=1)
        tree.remove_stream(1)
        with self.assertRaises(priority.MissingStreamError):
            tree.remove_stream(1)
        self.assertEqual(next(tree), 3)

    def test_invalid_reprioritization_preserves_weight_and_parent(self):
        for weight in (0, 257, "16"):
            with self.subTest(weight=weight):
                tree = priority.PriorityTree()
                tree.insert_stream(1, weight=32)
                tree.insert_stream(3, weight=16)
                with self.assertRaises(priority.BadWeightError):
                    tree.reprioritize(1, depends_on=3, weight=weight)
                self.assertCountEqual(islice(tree, 6), [1, 1, 1, 1, 3, 3])


class StreamTests(unittest.TestCase):
    def test_invalid_weight_assignment_preserves_previous_value(self):
        stream = priority.Stream(1, weight=32)
        with self.assertRaises(priority.BadWeightError):
            stream.weight = -1
        self.assertEqual(stream.weight, 32)

    def test_remove_unknown_child_preserves_existing_child(self):
        parent = priority.Stream(1)
        parent.add_child(priority.Stream(3))
        with self.assertRaises(ValueError):
            parent.remove_child(priority.Stream(5))
        parent.active = False
        self.assertEqual(parent.schedule(), 3)

    def test_add_and_schedule_child(self):
        parent = priority.Stream(1)
        child = priority.Stream(3)
        self.assertEqual(child.weight, 16)
        parent.add_child(child)
        self.assertIs(child.parent, parent)
        parent.active = False
        self.assertEqual(parent.schedule(), 3)

    def test_exclusive_child_and_removal(self):
        parent = priority.Stream(1)
        child = priority.Stream(3)
        middle = priority.Stream(5)
        parent.add_child(child)
        parent.add_child_exclusive(middle)
        self.assertEqual(parent.children, [middle])
        self.assertIs(child.parent, middle)
        parent.remove_child(middle)
        self.assertEqual(parent.children, [child])
        self.assertIs(child.parent, parent)


class ExampleTests(unittest.TestCase):
    def test_ex05_weighted_counts_and_percentages(self):
        with redirect_stdout(StringIO()) as output:
            ex05_compose.main()
        header, *rows = output.getvalue().splitlines()
        self.assertEqual(header, "前 70 次调度")
        self.assertCountEqual(rows, [
            "流 1（权重 64）获选 40 次，占 57.1%",
            "流 3（权重 32）获选 20 次，占 28.6%",
            "流 5（权重 16）获选 10 次，占 14.3%",
        ])

    def test_ex06_nonexclusive_stream_shares_turns(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.demonstrate(exclusive=False)
        self.assertEqual(output.getvalue().splitlines(), [
            "exclusive=False",
            "流 7 可发送时 [3, 5, 7, 3, 5, 7]",
            "流 7 阻塞后 [3, 5, 3, 5]",
        ])

    def test_ex06_exclusive_stream_precedes_children_until_blocked(self):
        with redirect_stdout(StringIO()) as output:
            ex06_options.demonstrate(exclusive=True)
        self.assertEqual(output.getvalue().splitlines(), [
            "exclusive=True",
            "流 7 可发送时 [7, 7, 7, 7, 7, 7]",
            "流 7 阻塞后 [3, 5, 3, 5]",
        ])

    def test_ex07_unicode_across_chunk_sizes(self):
        cases = (
            (1, [1, 3, 5] * 9 + [1, 3] + [1] * 8),
            (3, [1, 3, 5] * 3 + [1, 3, 1, 1]),
            (4, [1, 3, 5] * 3 + [1, 1]),
            (9, [1, 3, 5, 1, 3]),
            (32, [1, 3, 5]),
        )
        for chunk_bytes, expected_order in cases:
            with self.subTest(chunk_bytes=chunk_bytes):
                with patch.object(ex07_unicode, "CHUNK_BYTES", chunk_bytes):
                    with redirect_stdout(StringIO()) as output:
                        ex07_unicode.main()
                order, *resources = output.getvalue().splitlines()
                self.assertEqual(order, f"调度顺序 {expected_order}")
                self.assertEqual(resources, [
                    "流 1 中文首页.txt（18 字节）你好，世界！",
                    "流 3 问候🌏.txt（10 字节）你好🌏",
                    "流 5 café.txt（9 字节）咖啡☕",
                ])


if __name__ == "__main__":
    unittest.main()

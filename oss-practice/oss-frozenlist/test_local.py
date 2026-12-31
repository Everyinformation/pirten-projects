import unittest
from copy import copy

from frozenlist import FrozenList, PyFrozenList


class FrozenListLocalTests(unittest.TestCase):
    def test_construction_and_sequence_access(self):
        values = FrozenList((1, 2, 3))

        self.assertFalse(values.frozen)
        self.assertEqual(len(values), 3)
        self.assertEqual(values[0], 1)
        self.assertEqual(values[1:], [2, 3])
        self.assertEqual(list(values), [1, 2, 3])
        self.assertEqual(list(reversed(values)), [3, 2, 1])
        self.assertIn(2, values)

        values[0] = 0
        del values[-1]
        self.assertEqual(values, [0, 2])

    def test_mutation_methods(self):
        values = FrozenList([2, 4])

        values.insert(1, 3)
        values.append(5)
        values.extend([6, 7])
        self.assertEqual(values.index(4), 2)
        self.assertEqual(values.count(3), 1)
        self.assertEqual(values.pop(), 7)
        values.remove(6)
        values.reverse()
        self.assertEqual(values, [5, 4, 3, 2])

        values.clear()
        self.assertEqual(values, [])

    def test_freeze_and_hash(self):
        values = FrozenList([1, 2])

        with self.assertRaises(RuntimeError) as context:
            hash(values)
        self.assertEqual(str(context.exception), "Cannot hash unfrozen list.")

        values.freeze()
        self.assertTrue(values.frozen)
        self.assertEqual(hash(values), hash((1, 2)))

        operations = (
            lambda: values.__setitem__(0, 3),
            lambda: values.__delitem__(0),
            lambda: values.insert(0, 3),
            lambda: values.append(3),
            lambda: values.extend([3]),
            lambda: values.remove(1),
            lambda: values.clear(),
            lambda: values.reverse(),
            lambda: values.pop(),
        )
        for operation in operations:
            with self.assertRaises(RuntimeError):
                operation()

    def test_copy_preserves_state_and_storage(self):
        original = FrozenList([[1]])
        copied = copy(original)

        self.assertIsNot(copied, original)
        self.assertIs(copied[0], original[0])
        original.append(2)
        self.assertEqual(copied, [[1]])

        original.freeze()
        frozen_copy = copy(original)
        self.assertIsNot(frozen_copy, original)
        self.assertTrue(frozen_copy.frozen)
        with self.assertRaises(RuntimeError):
            frozen_copy.append(3)

    def test_comparisons_generic_alias_and_python_class(self):
        values = FrozenList([1, 2])

        self.assertEqual(values, [1, 2])
        self.assertNotEqual(values, [2, 1])
        self.assertLess(values, [1, 3])
        self.assertLessEqual(values, [1, 2])
        self.assertGreater(values, [0, 9])
        self.assertGreaterEqual(values, [1, 2])
        self.assertIsNotNone(FrozenList[int])

        python_values = PyFrozenList((1, 2))
        self.assertIsInstance(python_values, PyFrozenList)
        self.assertEqual(python_values, [1, 2])

    def test_empty_none_and_extreme_values(self):
        for empty in (FrozenList(), FrozenList(None), FrozenList([])):
            self.assertFalse(empty.frozen)
            self.assertEqual(empty, [])
            self.assertEqual(empty[:], [])
            empty.freeze()
            self.assertTrue(empty.frozen)
            self.assertEqual(hash(empty), hash(()))

        empty = FrozenList()
        with self.assertRaises(IndexError):
            empty.pop()
        with self.assertRaises(ValueError):
            empty.index("missing")
        with self.assertRaises(ValueError):
            empty.remove("missing")

        none_value = FrozenList([None])
        self.assertIsNone(none_value[0])
        none_value.freeze()
        self.assertEqual(hash(none_value), hash((None,)))

        extreme_values = [-(10**100), 10**100, float("-inf"), float("inf")]
        extreme = FrozenList(extreme_values)
        self.assertEqual(list(extreme), extreme_values)
        extreme.freeze()
        self.assertEqual(hash(extreme), hash(tuple(extreme_values)))

    def test_invalid_inputs(self):
        with self.assertRaises(TypeError):
            FrozenList(123)

        empty = FrozenList()
        with self.assertRaises(IndexError):
            empty[0]

    def test_error_paths(self):
        values = FrozenList([1, 2])

        with self.assertRaises(TypeError):
            values["first"]
        with self.assertRaises(TypeError):
            values["first"] = 3
        with self.assertRaises(TypeError):
            del values["first"]
        with self.assertRaises(TypeError):
            values[0:1] = 3
        with self.assertRaises(TypeError):
            values.insert("first", 3)
        with self.assertRaises(TypeError):
            values.pop("first")
        with self.assertRaises(IndexError):
            values.pop(100)

        self.assertEqual(values, [1, 2])


if __name__ == "__main__":
    unittest.main()

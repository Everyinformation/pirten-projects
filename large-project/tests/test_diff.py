from itertools import product
import unittest

from treeledger.diff import Change, compare
from treeledger.errors import PolicyError
from treeledger.models import FileEntry, Snapshot
from treeledger.policy import ScanPolicy


TIME = "2026-01-01T00:00:00Z"


class ComparisonTests(unittest.TestCase):
    def test_different_policy_requires_explicit_opt_in_even_for_empty_lists(self):
        old = Snapshot("/one", TIME, ())
        new = Snapshot("/one", TIME, (), ScanPolicy(("*.log",)))
        with self.assertRaises(PolicyError):
            compare(old, new)
        self.assertEqual(compare(old, new, allow_policy_mismatch=True), ())

    def test_compare_uses_content_fields_only(self):
        class AnnotatedEntry(FileEntry):
            note = "from a different source"

        fields = ("doc", 10, "f" * 64)
        old = Snapshot("/a", TIME, (FileEntry(*fields),))
        new = Snapshot("/b", TIME, (AnnotatedEntry(*fields),))
        self.assertEqual(compare(old, new), ())

    def test_cross_root_and_reverse(self):
        a = FileEntry("a", 1, "a" * 64)
        b = FileEntry("b", 2, "b" * 64)
        c = FileEntry("c", 3, "c" * 64)
        resized = FileEntry("b", 4, b.sha256)
        old = Snapshot("/one", TIME, (a, b))
        new = Snapshot("/two", TIME, (resized, c))
        self.assertEqual(
            compare(old, new),
            (Change("removed", "a"), Change("modified", "b"), Change("added", "c")),
        )
        self.assertEqual(
            compare(new, old),
            (Change("added", "a"), Change("modified", "b"), Change("removed", "c")),
        )
        self.assertEqual(compare(old, Snapshot("/copy", TIME, (a, b))), ())

    def test_all_three_file_inventories_against_mapping_comparison(self):
        # Absent or one of two same-size contents. Includes empty and identical pairs.
        paths = (".dot", "a/one", "资料")
        cases = []
        for states in product((None, "a", "b"), repeat=len(paths)):
            mapping = dict(zip(paths, states))
            entries = tuple(
                FileEntry(path, 1, value * 64) for path, value in mapping.items() if value
            )
            cases.append((mapping, Snapshot("/data", TIME, entries)))
        for (left, old), (right, new) in product(cases, repeat=2):
            expected = []
            for path in paths:
                if left[path] == right[path]:
                    continue
                if left[path] is None:
                    expected.append(Change("added", path))
                elif right[path] is None:
                    expected.append(Change("removed", path))
                else:
                    expected.append(Change("modified", path))
            self.assertEqual(compare(old, new), tuple(expected), (left, right))

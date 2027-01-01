from dataclasses import FrozenInstanceError
import unittest

from treeledger.models import FileEntry, Snapshot, SnapshotInfo


TIME = "2026-01-02T03:04:05.123456+00:00"
HASH = "a" * 64


class RecordTests(unittest.TestCase):
    def test_posix_paths_are_preserved(self):
        name = "资料/e\u0301\t\\\n"
        entry = FileEntry(name, 0, HASH)
        snapshot = Snapshot("/", TIME, (entry,))
        self.assertEqual(snapshot.entries[0].path, name)
        with self.assertRaises(FrozenInstanceError):
            entry.size = 2

    def test_reject_ambiguous_file_names(self):
        for path in ("", ".", "./a", "/a", "a/..", "../a", "a//b", "a/", "\0", "\udcff"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                FileEntry(path, 0, HASH)

    def test_reject_invalid_size_and_digest(self):
        for size in (-1, 2**63, 1.5, True):
            with self.subTest(size=size), self.assertRaises(ValueError):
                FileEntry("a", size, HASH)
        for digest in ("", "A" * 64, "g" * 64, "0" * 63, None):
            with self.subTest(digest=digest), self.assertRaises(ValueError):
                FileEntry("a", 1, digest)

    def test_header_validation(self):
        for root in ("relative", "/../a", "/a/", "//srv"):
            with self.subTest(root=root), self.assertRaises(ValueError):
                Snapshot(root, TIME, ())
        for stamp in ("yesterday", "2026-02-30T00:00:00Z", "2026-01-01T12:00:00+01:00"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                SnapshotInfo(1, "/", stamp, 0, 0)

    def test_snapshot_requires_unique_ordered_immutable_entries(self):
        a = FileEntry("a", 0, HASH)
        b = FileEntry("b", 0, HASH)
        for entries in ((b, a), (a, a), (None,), [a, b]):
            with self.subTest(entries=entries), self.assertRaises(ValueError):
                Snapshot("/data", TIME, entries)

    def test_history_requires_valid_ids_and_counts(self):
        for fields in ((0, 0, 0), (1, -1, 0), (1, 1, -1), (True, 1, 0), (1, 1, 0.5)):
            number, count, size = fields
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                SnapshotInfo(number, "/data", TIME, count, size)

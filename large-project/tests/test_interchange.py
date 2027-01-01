"""Portable inventories have no database IDs, live paths, or trusted cache fields."""

from dataclasses import replace
import json
import unittest

from treeledger.interchange import InterchangeError, dumps, loads
from treeledger.models import FileEntry, FileStamp, Snapshot
from treeledger.policy import ScanPolicy


class InterchangeTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = Snapshot(
            "/资料\n源", "2026-01-02T03:04:05.123456Z",
            (FileEntry("a\n\\\u2028", 0, "0" * 64, stamp=FileStamp(1, 2, 3, 4)),
             FileEntry("子目录/文件", 42, "a" * 64)),
            ScanPolicy(("*.tmp",), ("**/cache",)),
        )
        self.data = json.loads(dumps(self.snapshot))
        self.entry = self.data["entries"][0]

    def test_round_trip_is_deterministic_and_strips_local_state(self):
        encoded = dumps(self.snapshot)
        self.assertTrue(encoded.isascii())
        self.assertEqual(encoded.splitlines(), [encoded])
        self.assertEqual(set(self.data),
                         {"format", "version", "root", "captured_at", "policy", "entries"})
        self.assertEqual((self.data["format"], self.data["version"]), ("treeledger", 1))
        self.assertEqual(self.data["policy"], json.loads(self.snapshot.policy.to_json()))
        self.assertEqual(set(self.entry), {"path", "size", "sha256"})
        restored = loads(encoded)
        self.assertEqual(restored, self.snapshot)
        self.assertIsNone(restored.entries[0].stamp)
        self.assertEqual(dumps(restored), encoded)
        empty = replace(self.snapshot, entries=())
        self.assertEqual(loads(dumps(empty)), empty)

    def test_rejects_wrong_headers_and_shape(self):
        for change in (
            {"id": 5}, {"version": True}, {"version": 1.0}, {"version": 2},
            {"format": "other"}, {"captured_at": "yesterday"}, {"root": "/../etc"},
            {"root": "relative"}, {"root": None}, {"entries": {}}, {"entries": [None]},
            {"policy": None}, {"policy": self.snapshot.policy.to_json()},
            {"policy": self.data["policy"] | {"version": True}},
            {"policy": self.data["policy"] | {"exclude": ["../x"]}},
        ):
            with self.subTest(change=change), self.assertRaises(InterchangeError):
                loads(json.dumps(self.data | change))
        for key in self.data:
            data = self.data.copy()
            del data[key]
            with self.subTest(missing=key), self.assertRaises(InterchangeError):
                loads(json.dumps(data))

    def test_invalid_entries_and_inconsistent_exclusions(self):
        for change in (
            {"stamp": [1, 2, 3, 4]}, {"mtime_ns": 1}, {"path": "../file"},
            {"path": "a//b"}, {"path": "/absolute"}, {"path": "\udc80"},
            {"size": True}, {"size": -1}, {"size": 2**63}, {"sha256": "A" * 64},
            {"path": "dir/item.tmp"}, {"path": "dir/cache/deeper/child"},
        ):
            with self.subTest(change=change), self.assertRaises(InterchangeError):
                loads(json.dumps(self.data | {"entries": [self.entry | change]}))
        # A file rule does not exclude a directory, or vice versa.
        data = self.data | {"entries": [self.entry | {"path": "dir.tmp/cache"}]}
        self.assertEqual(loads(json.dumps(data)).entries[0].path, "dir.tmp/cache")

    def test_rejects_duplicates_reordering_and_file_directory_conflicts(self):
        for paths in (("a", "a"), ("b", "a"), ("a", "a!", "a/b/c")):
            entries = [self.entry | {"path": path} for path in paths]
            with self.subTest(paths=paths), self.assertRaises(InterchangeError):
                loads(json.dumps(self.data | {"entries": entries}))

    def test_rejects_duplicate_fields_at_all_levels(self):
        encoded = dumps(self.snapshot)
        for name, value in (("format", '"treeledger"'), ("exclude", "[]"), ("size", "0")):
            field = f'"{name}":'
            data = encoded.replace(field, f"{field}{value},{field}", 1)
            self.assertNotEqual(data, encoded)
            with self.subTest(name=name), self.assertRaises(InterchangeError):
                loads(data)

    def test_bad_json_nonfinite_numbers_and_deep_input_do_not_leak_input(self):
        for text in (
            None, b"{}", "null", "[]", "{}", "marker", '{"marker":',
            "[" * 3000 + "]" * 3000, dumps(self.snapshot) + " marker",
            *(dumps(self.snapshot).replace('"size":0', f'"size":{number}')
              for number in ("NaN", "Infinity", "-Infinity", "1e999", "0.0")),
        ):
            with self.assertRaises(InterchangeError) as error:
                loads(text)
            self.assertNotIn("marker", str(error.exception))

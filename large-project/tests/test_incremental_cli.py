"""Verify which files the capture command actually hashes across snapshots."""

import contextlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from treeledger import scanner
from treeledger.cli import main
from treeledger.diff import Change, compare
from treeledger.storage import load_snapshot


class IncrementalCommandTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.db = self.base / "history.sqlite3"
        self.root = self.base / "data"
        self.root.mkdir()
        (self.root / "same").write_bytes(b"unchanged")

    def capture(self, root, *options, hashed):
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr),
            patch.object(scanner, "_read_file", wraps=scanner._read_file) as read,
        ):
            status = main(["--db", str(self.db), "capture", str(root), *options])
        self.assertEqual((status, stderr.getvalue()), (0, ""))
        self.assertCountEqual([call.args[1] for call in read.call_args_list], hashed)
        return int(stdout.getvalue())

    def test_first_run_canonical_root_and_explicit_opt_in(self):
        subdir = self.root / "sub"
        subdir.mkdir()
        self.assertEqual(self.capture(self.root, "--incremental", hashed=["same"]), 1)
        self.assertEqual(self.capture(subdir / "..", "--incremental", hashed=[]), 2)
        self.assertEqual(self.capture(self.root, hashed=["same"]), 3)

    def test_no_reuse_across_roots_or_policies_even_for_the_same_inode(self):
        other = self.base / "copy"
        other.mkdir()
        (other / "same").hardlink_to(self.root / "same")
        self.capture(self.root, hashed=["same"])
        self.capture(other, "--incremental", hashed=["same"])
        self.capture(self.root, "--incremental", "--exclude", "*.log", hashed=["same"])
        # The latest compatible snapshot need not be the latest in history.
        self.capture(self.root, "--incremental", hashed=[])

    def test_cross_process_reuse_and_complete_inventory_after_changes(self):
        edited = self.root / "edit"
        edited.write_bytes(b"old")
        (self.root / "gone").touch()
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "treeledger", "--db", self.db,
             "capture", self.root],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
            timeout=10, check=True,
        )
        old = int(result.stdout)
        edited.write_bytes(b"new")
        os.utime(edited, (1, 1))
        (self.root / "gone").unlink()
        (self.root / "added").touch()
        new = self.capture(self.root, "--incremental", hashed=["added", "edit"])
        baseline, current = load_snapshot(self.db, old), load_snapshot(self.db, new)
        self.assertEqual(compare(baseline, current), (
            Change("added", "added"), Change("modified", "edit"), Change("removed", "gone"),
        ))
        self.assertEqual(current.entries, scanner.scan(self.root).entries)
        self.capture(self.root, "--incremental", hashed=[])

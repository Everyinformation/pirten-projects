from datetime import datetime, timedelta
from dataclasses import replace
import hashlib
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from treeledger.errors import ScanError
from treeledger.models import FileEntry, FileStamp
from treeledger.policy import ScanPolicy
from treeledger import scanner
from treeledger.scanner import scan


class ScannerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "source"
        self.root.mkdir()

    def test_empty_tree_uses_canonical_root_and_utc_time(self):
        (self.root / "sub").mkdir()
        result = scan(self.root / "sub" / "..")
        self.assertEqual(result.entries, ())
        self.assertEqual(result.root, str(self.root.resolve()))
        self.assertEqual(datetime.fromisoformat(result.captured_at).utcoffset(), timedelta(0))

    def test_sorted_regular_files_with_exact_names_sizes_and_digests(self):
        (self.root / "a").mkdir()
        files = {
            "a/测试\nfile": bytes(range(256)),
            "a!": b"",
            ".hidden": b"hi",
            "file\\name": b"binary\x00data",
        }
        for path, data in files.items():
            (self.root / path).write_bytes(data)
        with patch("treeledger.scanner._BLOCK_SIZE", 7):
            result = scan(self.root)
        expected = tuple(
            FileEntry(path, len(data), hashlib.sha256(data).hexdigest())
            for path, data in sorted(files.items())
        )
        self.assertEqual(result.entries, expected)

    def test_hard_links_count_separately_and_symlinks_and_fifo_are_skipped(self):
        original = self.root / "original"
        original.write_bytes(b"content")
        (self.root / "hard").hardlink_to(original)
        (self.root / "soft").symlink_to(original)
        (self.root / "loop").symlink_to(self.root)
        (self.root / "broken").symlink_to("absent")
        os.mkfifo(self.root / "pipe")
        entries = scan(self.root).entries
        self.assertEqual([entry.path for entry in entries], ["hard", "original"])
        self.assertEqual(entries[0].sha256, entries[1].sha256)

    def test_invalid_roots(self):
        file = self.root / "file"
        file.touch()
        link = self.root / "link"
        link.symlink_to(self.root)
        for root in (file, link, str(link) + "/", str(link) + "/.", self.root / "absent",
                     "", None, 1, os.fsencode(self.root), "bad\0path"):
            with self.subTest(root=root), self.assertRaises(ScanError):
                scan(root)

    def test_redirected_ancestor_cannot_change_the_recorded_root(self):
        alias = self.root.parent / "alias"
        other = self.root.parent / "other"
        for parent in (self.root, other):
            (parent / "data").mkdir(parents=True)
        alias.symlink_to(self.root)
        realpath = os.path.realpath

        def redirect_after_resolving(name, *, strict):
            resolved = realpath(name, strict=strict)
            alias.unlink()
            alias.symlink_to(other)
            return resolved

        with patch("treeledger.scanner.os.path.realpath", side_effect=redirect_after_resolving):
            with self.assertRaisesRegex(ScanError, "changed"):
                scan(alias / "data")

    def test_invalid_policy_or_baseline_fails_before_traversal(self):
        with patch("treeledger.scanner.os.listdir", side_effect=AssertionError("unexpected walk")):
            for options in ({"policy": None}, {"baseline": {}}):
                with self.subTest(options=options), self.assertRaises(ScanError):
                    scan(self.root, **options)

    def test_name_with_invalid_utf8_bytes_is_rejected(self):
        (self.root / os.fsdecode(b"bad-\xff")).touch()
        with self.assertRaises(ScanError):
            scan(self.root)

    def test_new_file_after_listing_invalidates_the_inventory(self):
        listdir = os.listdir

        def add_after_listing(fd):
            names = listdir(fd)
            (self.root / "late").touch()
            os.utime(self.root, (1, 1))
            return names

        with patch("treeledger.scanner.os.listdir", side_effect=add_after_listing):
            with self.assertRaisesRegex(ScanError, "changed"):
                scan(self.root)

    def test_unreadable_subdirectory_fails_the_whole_scan(self):
        (self.root / "blocked").mkdir()
        with patch(
            "treeledger.scanner.os.listdir",
            side_effect=[["blocked"], PermissionError("denied")],
        ):
            with self.assertRaisesRegex(ScanError, "blocked.*denied"):
                scan(self.root)

    def test_read_error_and_unexpected_eof_fail_the_scan(self):
        (self.root / "sample").write_bytes(b"data")
        with patch("treeledger.scanner.os.read", side_effect=PermissionError("denied")):
            with self.assertRaisesRegex(ScanError, "sample.*denied"):
                scan(self.root)
        with patch("treeledger.scanner.os.read", return_value=b""):
            with self.assertRaisesRegex(ScanError, "short read"):
                scan(self.root)

    def test_same_size_edit_during_read_is_detected(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        read = os.read

        def edit_after_read(fd, size):
            block = read(fd, size)
            if block:
                target.write_bytes(b"new")
                # Force a different mtime on coarse timestamp filesystems.
                os.utime(target, (1, 1))
            return block

        with patch("treeledger.scanner.os.read", side_effect=edit_after_read):
            with self.assertRaisesRegex(ScanError, "changed.*sample"):
                scan(self.root)

    def test_growth_during_read_stops_at_original_size(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        read = os.read

        def append_before_read(fd, size):
            if target.stat().st_size == 3:
                with target.open("ab") as stream:
                    stream.write(b"more")
            return read(fd, size)

        with patch("treeledger.scanner.os.read", side_effect=append_before_read):
            with self.assertRaisesRegex(ScanError, "grew.*sample"):
                scan(self.root)

    def test_file_replaced_between_stat_and_open(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        replacement = self.root.parent / "other"
        replacement.write_bytes(b"new")
        open_fd = os.open

        def swap_then_open(name, flags, *, dir_fd):
            if name == target.name:
                replacement.replace(target)
            return open_fd(name, flags, dir_fd=dir_fd)

        with patch("treeledger.scanner.os.open", side_effect=swap_then_open):
            with self.assertRaisesRegex(ScanError, "changed before reading.*sample"):
                scan(self.root)

    def test_path_replaced_while_original_is_open_is_detected(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        replacement = self.root.parent / "replacement"
        replacement.write_bytes(b"new")
        read = os.read

        def swap_after_read(fd, size):
            block = read(fd, size)
            if block:
                replacement.replace(target)
            return block

        with patch("treeledger.scanner.os.read", side_effect=swap_after_read):
            with self.assertRaisesRegex(ScanError, "changed.*sample"):
                scan(self.root)

    def test_incremental_requires_complete_matching_local_evidence(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        baseline = scan(self.root)
        entry, = baseline.entries
        stamp = entry.stamp
        self.assertIsInstance(stamp, FileStamp)
        # Every single mismatch must force a read, even with a plausible digest.
        for candidate in (
            replace(entry, stamp=None), replace(entry, size=entry.size + 1),
            *(replace(entry, stamp=replace(stamp, **{name: getattr(stamp, name) + 1}))
              for name in ("mtime_ns", "ctime_ns", "inode", "device")),
        ):
            stale = replace(baseline, entries=(replace(candidate, sha256="0" * 64),))
            with self.subTest(stamp=candidate.stamp):
                self.assertEqual(scan(self.root, baseline=stale).entries, baseline.entries)
        for stale in (replace(baseline, root="/elsewhere"),
                      replace(baseline, policy=ScanPolicy(("other",)))):
            with patch.object(scanner, "_read_file", wraps=scanner._read_file) as read:
                scan(self.root, baseline=stale)
                read.assert_called_once()

    def test_out_of_range_timestamp_disables_reuse_without_losing_content(self):
        target = self.root / "sample"
        target.write_bytes(b"abc")
        previous, = scan(self.root).entries
        stamp = previous.stamp
        for mtime in (2**63, 2**64 - 1, 2**64, -(2**63) - 1):
            with self.subTest(mtime=mtime), target.open("rb") as stream:
                info = SimpleNamespace(st_mtime_ns=mtime, st_ctime_ns=stamp.ctime_ns,
                                       st_dev=stamp.device, st_ino=stamp.inode, st_size=3)
                entry = scanner._inventory_file(stream.fileno(), previous.path, info,
                                                replace(previous, sha256="0" * 64))
                self.assertEqual(entry, previous)
                if 0 <= mtime < 2**64:
                    self.assertEqual(entry.stamp.mtime_ns, mtime)
                else:
                    self.assertIsNone(entry.stamp)

    def test_incremental_detects_overwrite_and_replacement_with_restored_mtime(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        initial = target.stat()
        baseline = scan(self.root)
        target.write_bytes(b"new")
        os.utime(target, ns=(initial.st_atime_ns, initial.st_mtime_ns))
        if target.stat().st_ctime_ns != initial.st_ctime_ns:
            self.assertEqual(scan(self.root, baseline=baseline).entries, scan(self.root).entries)
        other = self.root.parent / "other"
        other.write_bytes(b"abc")
        os.utime(other, ns=(initial.st_atime_ns, initial.st_mtime_ns))
        other.replace(target)
        self.assertEqual(scan(self.root, baseline=baseline).entries, scan(self.root).entries)

    def test_incremental_hit_still_checks_read_access_and_rechecks_file(self):
        target = self.root / "sample"
        target.write_bytes(b"old")
        baseline = scan(self.root)
        open_fd = os.open

        def deny_file(name, flags, *, dir_fd):
            if name == target.name:
                raise PermissionError("denied")
            return open_fd(name, flags, dir_fd=dir_fd)

        with patch("treeledger.scanner.os.open", side_effect=deny_file):
            with self.assertRaisesRegex(ScanError, "denied"):
                scan(self.root, baseline=baseline)

        inventory = scanner._inventory_file

        def edit_after_hit(*args):
            entry = inventory(*args)
            target.write_bytes(b"longer")
            return entry

        with patch.object(scanner, "_inventory_file", side_effect=edit_after_hit), \
             patch.object(scanner, "_read_file", side_effect=AssertionError("unexpected read")):
            with self.assertRaisesRegex(ScanError, "changed.*sample"):
                scan(self.root, baseline=baseline)

"""End-to-end portable JSON, including I/O and cache isolation."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from treeledger.scanner import scan
from treeledger.storage import import_snapshot, list_snapshots, load_snapshot, save_snapshot
from treeledger.transfer import write_snapshot


class TransferTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "源"
        self.root.mkdir()
        self.source = self.root / "文\n件"
        self.source.write_bytes(b"example")
        (self.root / "skip.log").touch()
        self.db = self.base / "db #?%"
        self.manifest = self.base / "manifest.json"

    def run_cli(self, *args, data=b"", status=0):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "treeledger", "--db", self.db, *args],
            cwd=Path(__file__).resolve().parents[1], input=data, capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, status, result.stderr)
        if status:
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            self.assertNotIn(b"marker", result.stderr)
            self.assertFalse(result.stdout)
        else:
            self.assertFalse(result.stderr)
        return result.stdout

    def test_file_and_pipe_round_trip_after_source_removal(self):
        self.run_cli("capture", self.root, "--exclude", "*.log")
        original = load_snapshot(self.db, 1)
        self.assertIsNotNone(original.entries[0].stamp)
        self.source.unlink()
        (self.root / "skip.log").unlink()
        self.root.rmdir()
        self.assertEqual(self.run_cli("export", "1", self.manifest), b"")
        self.assertEqual(self.manifest.stat().st_mode & 0o077, 0)
        document = self.run_cli("export", "1")
        self.assertEqual(document, self.manifest.read_bytes())
        self.assertEqual(self.run_cli("import", self.manifest), b"2\n")
        self.assertEqual(self.run_cli("diff", "1", "2"), b"No changes.\n")
        self.db = self.base / "copy"
        self.assertEqual(self.run_cli("import", "-", data=document), b"1\n")
        self.assertEqual(self.run_cli("export", "1", "-"), document)
        restored = load_snapshot(self.db, 1)
        self.assertEqual(restored, original)
        self.assertIsNone(restored.entries[0].stamp)

    def test_import_treats_root_as_data_and_cannot_seed_cache(self):
        snapshot = scan(self.root)
        import_snapshot(self.db, snapshot)
        self.assertTrue(all(f.stamp is None for f in load_snapshot(self.db, 1).entries))
        data = json.loads(self.run_cli("export", "1"))
        loop = self.base / "loop"
        loop.symlink_to(loop)
        data["root"] = str(loop)
        self.run_cli("import", data=json.dumps(data).encode())
        self.assertEqual(load_snapshot(self.db, 2).root, str(loop))
        data["root"] = str(self.root)
        data["entries"][0]["sha256"] = "f" * 64
        self.run_cli("import", data=json.dumps(data).encode())
        self.run_cli("capture", self.root, "--incremental")
        self.assertEqual(load_snapshot(self.db, 4).entries, snapshot.entries)

    def test_failed_input_does_not_create_database_or_append(self):
        self.run_cli("import", data=b'{"marker":null}', status=2)
        self.manifest.write_bytes(b"marker\xff")
        self.run_cli("import", self.manifest, status=2)
        self.manifest.unlink()
        os.mkfifo(self.manifest)
        self.run_cli("import", self.manifest, status=2)
        self.assertFalse(self.db.exists())
        save_snapshot(self.db, scan(self.root))
        data = self.run_cli("export", "1")
        self.run_cli("import", data=data[:-3], status=2)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("""CREATE TRIGGER reject BEFORE INSERT ON files
                            BEGIN SELECT RAISE(ABORT, 'rollback import'); END""")
        self.run_cli("import", data=data, status=2)
        self.assertEqual(len(list_snapshots(self.db)), 1)

    def test_export_never_clobbers_or_publishes_a_partial_document(self):
        save_snapshot(self.db, scan(self.root))
        self.manifest.write_bytes(b"previous")
        alias = self.base / "alias"
        alias.symlink_to(self.db)
        for dest in (self.db, alias, self.manifest, Path(str(self.db) + "-journal"),
                     Path(str(self.db) + "-wal"), Path(str(self.db) + "-shm")):
            with self.subTest(dest=dest):
                self.run_cli("export", "1", dest, status=2)
        self.assertEqual(self.manifest.read_bytes(), b"previous")
        self.manifest.unlink()
        self.run_cli("export", "99", self.manifest, status=2)
        self.assertFalse(self.manifest.exists())
        before = set(self.base.iterdir())
        with patch("treeledger.transfer.os.link", side_effect=OSError("failed")):
            with self.assertRaises(OSError):
                write_snapshot(self.db, 1, self.manifest)
        self.assertEqual(set(self.base.iterdir()), before)
        self.assertEqual(len(list_snapshots(self.db)), 1)

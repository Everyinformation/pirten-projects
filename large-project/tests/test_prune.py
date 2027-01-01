"""Retention across roots, with real SQLite transactions and CLI output."""

from contextlib import closing, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import sqlite3
import tempfile
import unittest

from treeledger.cli import main
from treeledger.errors import StorageError
from treeledger.models import FileEntry, Snapshot
from treeledger.storage import list_snapshots, load_snapshot, prune_snapshots, save_snapshot


class PruneTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "history.sqlite3"
        self.full = Snapshot(
            str(self.db.parent / "a"), "2026-01-02T00:00:00Z",
            (FileEntry("note", 3, "a" * 64),),
        )
        self.empty = Snapshot(str(self.db.parent / "b"), "2026-01-01T00:00:00Z", ())

    def command(self, *args, status=0):
        output, error = StringIO(), StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            result = main(["--db", str(self.db), "prune", *args])
        self.assertEqual(result, status, error.getvalue())
        if status:
            self.assertTrue(error.getvalue())
            self.assertEqual(output.getvalue(), "")
        else:
            self.assertEqual(error.getvalue(), "")
        return output.getvalue()

    def test_preview_and_delete_by_id_across_roots_regardless_of_timestamp(self):
        for snapshot in (self.full, self.empty, self.full, self.empty):
            save_snapshot(self.db, snapshot)
        original = self.db.read_bytes()
        self.assertEqual(self.command("--keep-last", "2", "--dry-run"), "1\n2\n")
        self.assertEqual(self.db.read_bytes(), original)
        self.assertEqual(self.command("--keep-last", "2"), "1\n2\n")
        self.assertEqual([row.id for row in list_snapshots(self.db)], [3, 4])
        self.assertEqual(load_snapshot(self.db, 3), self.full)
        self.assertEqual(load_snapshot(self.db, 4), self.empty)
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("SELECT snapshot_id FROM files").fetchall(), [(3,)])
        self.assertEqual(self.command("--keep-last", "2"), "")
        self.assertEqual(prune_snapshots(self.db, 2**63 - 1), ())
        self.assertEqual(prune_snapshots(self.db, 1), (3,))
        self.assertEqual(save_snapshot(self.db, self.full), 5)

    def test_bad_arguments_never_delete(self):
        save_snapshot(self.db, self.full)
        save_snapshot(self.db, self.empty)
        original = self.db.read_bytes()
        self.command(status=2)
        for value in (0, -1, 2**63, True, 1.0, None):
            with self.subTest(value=value):
                with self.assertRaises(StorageError):
                    prune_snapshots(self.db, value)
                self.command("--keep-last", str(value), status=2)
        with self.assertRaises(StorageError):
            prune_snapshots(self.db, 1, dry_run=0)
        self.assertEqual(self.db.read_bytes(), original)

    def test_missing_empty_or_unrelated_database_never_initialized(self):
        for options in ((), ("--dry-run",)):
            self.command("--keep-last", "1", *options, status=2)
            self.assertFalse(self.db.exists())
        self.db.touch()
        self.command("--keep-last", "1", status=2)
        self.assertEqual(self.db.stat().st_size, 0)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("CREATE TABLE unrelated(id INTEGER)")
        original = self.db.read_bytes()
        self.command("--keep-last", "1", status=2)
        self.assertEqual(self.db.read_bytes(), original)

    def test_hard_link_allows_only_preview(self):
        save_snapshot(self.db, self.full)
        save_snapshot(self.db, self.empty)
        alias = self.db.with_name("alias")
        alias.hardlink_to(self.db)
        self.assertEqual(prune_snapshots(alias, 1, dry_run=True), (1,))
        with self.assertRaisesRegex(StorageError, "hard links"):
            prune_snapshots(self.db, 1)
        self.assertEqual(load_snapshot(alias, 1), self.full)

    def test_header_delete_failure_restores_all_file_rows(self):
        for _ in range(3):
            save_snapshot(self.db, self.full)
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("""
                CREATE TRIGGER stop BEFORE DELETE ON snapshots WHEN OLD.id = 2
                BEGIN SELECT RAISE(ABORT, 'stop prune'); END
            """)
        self.command("--keep-last", "1", status=2)
        for number in (1, 2, 3):
            self.assertEqual(load_snapshot(self.db, number), self.full)

    def test_v1_with_gaps_pruned_without_migration(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executescript("""
                PRAGMA application_id = 0x544C4447;
                PRAGMA user_version = 1;
                CREATE TABLE snapshots (
                    id INTEGER PRIMARY KEY, root TEXT NOT NULL, captured_at TEXT NOT NULL
                );
                CREATE TABLE files (
                    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
                    path TEXT NOT NULL, size INTEGER NOT NULL CHECK (size >= 0),
                    sha256 TEXT NOT NULL, PRIMARY KEY (snapshot_id, path)
                ) WITHOUT ROWID;
            """)
            conn.executemany("INSERT INTO snapshots VALUES (?, ?, ?)", [
                (number, self.full.root, self.full.captured_at) for number in (3, 6, 20, 100)
            ])
            conn.executemany("INSERT INTO files VALUES (?, 'note', 3, ?)", [
                (number, "a" * 64) for number in (3, 6, 20, 100)
            ])
        self.assertEqual(prune_snapshots(self.db, 2), (3, 6))
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (1,))
        self.assertEqual([row.id for row in list_snapshots(self.db)], [20, 100])
        self.assertEqual(load_snapshot(self.db, 20), self.full)
        self.assertEqual(save_snapshot(self.db, self.empty), 101)

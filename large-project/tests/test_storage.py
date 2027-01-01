"""Exercise the storage boundary using real, temporary SQLite files."""

from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest

from treeledger.errors import StorageError
from treeledger.models import FileEntry, FileStamp, Snapshot, SnapshotInfo
from treeledger.policy import ScanPolicy
from treeledger.storage import list_snapshots, load_snapshot, save_snapshot, validate_location


class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.db = self.base / "快照 %23?mode=ro#.sqlite3"
        self.root = self.base / "data"
        self.root.mkdir()
        self.timestamp = "2026-01-01T00:00:00Z"
        self.empty = Snapshot(str(self.root), self.timestamp, ())
        self.full = Snapshot(str(self.root), self.timestamp, (
            FileEntry("a'b\n", 7, "0" * 64),
            FileEntry("子目录/文件", 13, "f" * 64),
        ))

    def execute(self, sql):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute(sql)

    def create_v1(self):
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
            conn.execute("INSERT INTO snapshots VALUES (7, ?, ?)",
                         (self.full.root, self.timestamp))
            conn.executemany("INSERT INTO files VALUES (7, ?, ?, ?)",
                             ((e.path, e.size, e.sha256) for e in self.full.entries))

    def test_v1_reads_are_unchanged_and_first_write_preserves_history(self):
        self.create_v1()
        original = self.db.read_bytes()
        self.assertEqual(load_snapshot(self.db, 7), self.full)
        self.assertEqual(list_snapshots(self.db)[0].policy, ScanPolicy())
        self.assertEqual(self.db.read_bytes(), original)
        policy = ScanPolicy(("*.log", "字'符"), ("cache/",))
        filtered = Snapshot(self.empty.root, self.timestamp, (), policy)
        self.assertEqual(save_snapshot(self.db, filtered), 8)
        self.assertEqual(load_snapshot(self.db, 8), filtered)
        self.assertEqual(load_snapshot(self.db, 7), self.full)
        self.assertEqual([row.policy for row in list_snapshots(self.db)], [ScanPolicy(), policy])

    def test_failed_v1_append_rolls_back_migration(self):
        self.create_v1()
        self.execute("""CREATE TRIGGER stop BEFORE INSERT ON files
                        BEGIN SELECT RAISE(ABORT, 'rollback migration'); END""")
        with self.assertRaisesRegex(StorageError, "rollback migration"):
            save_snapshot(self.db, self.full)
        with closing(sqlite3.connect(self.db)) as conn:
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone(), (1,))
            self.assertEqual(len(conn.execute("PRAGMA table_info(snapshots)").fetchall()), 3)
        self.assertEqual(load_snapshot(self.db, 7), self.full)

    def test_invalid_stored_policy_is_never_treated_as_empty(self):
        save_snapshot(self.db, self.full)
        self.execute("UPDATE snapshots SET policy = '{}'")
        with self.assertRaises(StorageError):
            list_snapshots(self.db)
        with self.assertRaises(StorageError):
            load_snapshot(self.db, 1)

    def test_v2_read_and_upgrade_and_large_stamp_fields(self):
        self.create_v1()
        self.execute("ALTER TABLE snapshots ADD COLUMN policy TEXT")
        self.execute("UPDATE snapshots SET policy = '" + ScanPolicy().to_json() + "'")
        self.execute("PRAGMA user_version = 2")
        before = self.db.read_bytes()
        self.assertIsNone(load_snapshot(self.db, 7).entries[0].stamp)
        self.assertEqual(before, self.db.read_bytes())
        stamp = FileStamp(-1, 123, 2**63 + 1, 2**64 - 1)
        entry = FileEntry("one", 0, "a" * 64, stamp=stamp)
        number = save_snapshot(self.db, Snapshot(self.empty.root, self.timestamp, (entry,)))
        self.assertEqual(load_snapshot(self.db, number).entries[0].stamp, stamp)
        self.assertIsNone(load_snapshot(self.db, 7).entries[0].stamp)
        self.execute("UPDATE files SET stamp = '[true,1,2,3]'")
        with self.assertRaises(StorageError):
            load_snapshot(self.db, number)

    def test_round_trip_and_history_across_connections(self):
        for index, snapshot in enumerate((self.empty, self.full, self.full), start=1):
            self.assertEqual(save_snapshot(self.db, snapshot), index)
        self.assertTrue(self.db.is_file())
        self.root.rmdir()
        self.assertEqual(load_snapshot(self.db, 1), self.empty)
        self.assertEqual(load_snapshot(self.db, 2), self.full)
        self.assertEqual(load_snapshot(self.db, 3), self.full)
        self.assertEqual(list_snapshots(self.db), (
            SnapshotInfo(1, str(self.root), self.timestamp, 0, 0),
            SnapshotInfo(2, str(self.root), self.timestamp, 2, 20),
            SnapshotInfo(3, str(self.root), self.timestamp, 2, 20),
        ))

    def test_reads_never_initialize_a_missing_or_empty_database(self):
        with self.assertRaises(StorageError):
            list_snapshots(self.db)
        with self.assertRaises(StorageError):
            load_snapshot(self.db, 1)
        self.assertFalse(self.db.exists())
        self.db.touch()
        with self.assertRaises(StorageError):
            list_snapshots(self.db)
        self.assertEqual(self.db.stat().st_size, 0)
        self.assertEqual(save_snapshot(self.db, self.empty), 1)

    def test_invalid_and_missing_ids(self):
        save_snapshot(self.db, self.full)
        for number in (2, -1, 0, True, 2**63, "1"):
            with self.subTest(number=number), self.assertRaises(StorageError):
                load_snapshot(self.db, number)

    def test_rejects_database_in_tree_even_through_a_symlink(self):
        alias = self.base / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        for db in (self.root, self.root / "db", alias / "db", self.base / "data/../data/db"):
            with self.subTest(db=db), self.assertRaises(StorageError):
                save_snapshot(db, self.empty)
        self.assertFalse((self.root / "db").exists())
        validate_location(self.base / "data.sqlite3", self.root)

    def test_database_hard_links_allow_reads_but_block_writes(self):
        save_snapshot(self.db, self.full)
        alias = self.root / "alias"
        alias.hardlink_to(self.db)
        with self.assertRaisesRegex(StorageError, "hard links"):
            validate_location(self.db, self.root)
        with self.assertRaisesRegex(StorageError, "hard links"):
            save_snapshot(self.db, self.full)
        self.assertEqual(load_snapshot(alias, 1), self.full)
        self.assertEqual(len(list_snapshots(self.db)), 1)

    def test_rejects_fifo_or_directory_as_database(self):
        os.mkfifo(self.db)
        for path in (self.db, self.base):
            with self.subTest(path=path):
                with self.assertRaisesRegex(StorageError, "regular file"):
                    save_snapshot(path, self.empty)
                with self.assertRaisesRegex(StorageError, "regular file"):
                    list_snapshots(path)

    def test_invalid_database_paths_fail_before_opening(self):
        loop = self.base / "loop"
        loop.symlink_to(loop)
        plain = self.base / "file"
        plain.touch()
        for db in (loop, plain / "child"):
            with self.subTest(db=db), self.assertRaises(StorageError):
                validate_location(db, self.root)

    def test_failed_file_insert_rolls_back_header_and_preceding_files(self):
        save_snapshot(self.db, self.empty)
        self.execute("""
            CREATE TRIGGER fail_insert BEFORE INSERT ON files WHEN NEW.size = 13
            BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END
        """)
        with self.assertRaisesRegex(StorageError, "synthetic write failure"):
            save_snapshot(self.db, self.full)
        self.assertEqual(len(list_snapshots(self.db)), 1)
        self.assertEqual(load_snapshot(self.db, 1), self.empty)
        self.execute("DROP TRIGGER fail_insert")
        self.assertEqual(save_snapshot(self.db, self.full), 2)
        self.assertEqual(load_snapshot(self.db, 2), self.full)

    def assert_rejected_without_changes(self):
        original = self.db.read_bytes()
        with self.assertRaises(StorageError):
            save_snapshot(self.db, self.full)
        with self.assertRaises(StorageError):
            list_snapshots(self.db)
        with self.assertRaises(StorageError):
            load_snapshot(self.db, 1)
        self.assertEqual(self.db.read_bytes(), original)

    def test_rejects_foreign_database_and_arbitrary_content(self):
        for sql in ("CREATE TABLE other(x)", "PRAGMA application_id = 17", "PRAGMA user_version = 1"):
            with self.subTest(sql=sql):
                self.execute(sql)
                self.assert_rejected_without_changes()
                self.db.unlink()
        self.db.write_bytes(b"This is a plain text file.\n")
        self.assert_rejected_without_changes()

    def test_rejects_unsupported_ledger_version(self):
        save_snapshot(self.db, self.empty)
        self.execute("PRAGMA user_version = 42")
        self.assert_rejected_without_changes()

    def test_malformed_stored_data_raises_storage_error(self):
        save_snapshot(self.db, self.full)
        self.execute("UPDATE files SET sha256 = 'invalid'")
        with self.assertRaises(StorageError):
            load_snapshot(self.db, 1)
        self.execute("UPDATE snapshots SET root = 'not-absolute'")
        with self.assertRaises(StorageError):
            list_snapshots(self.db)

"""Versioned SQLite storage for complete directory snapshots."""

from collections.abc import Iterator
from contextlib import closing, contextmanager
import json
from pathlib import Path
import sqlite3
import stat
from typing import Literal

from .errors import StorageError
from .models import FileEntry, FileStamp, Snapshot, SnapshotInfo
from .policy import ScanPolicy


_APPLICATION_ID = 0x544C4447  # TLDG
_VERSION = 3
_DEFAULT_POLICY = ScanPolicy().to_json()


def _resolve(path: Path) -> Path:
    try:
        return Path(path).resolve()
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise StorageError(f"Cannot resolve database or scan path: {exc}") from exc


def database_files(db: Path) -> tuple[Path, ...]:
    """Resolve an existing database or a new file in an existing directory."""
    try:
        db = Path(db)
        try:
            db.lstat()
        except FileNotFoundError:
            path = db.parent.resolve(strict=True) / db.name
        else:
            path = db.resolve(strict=True)
        return (path, *(Path(str(path) + suffix) for suffix in ("-journal", "-wal", "-shm")))
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise StorageError(f"Cannot resolve database path: {exc}") from exc


def _database_path(db: Path, *, root: Path | None = None, write: bool = False) -> Path:
    path, *journals = database_files(db)
    if root is not None and path.is_relative_to(_resolve(root)):
        raise StorageError("The database must be outside the scanned directory")
    try:
        # A journal can appear or disappear under a concurrent SQLite writer.
        for journal in journals:
            try:
                sidecar = journal.lstat()
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(sidecar.st_mode) or sidecar.st_nlink != 1:
                raise StorageError("Unsafe database journal path")
        metadata = path.stat()
    except FileNotFoundError:
        return path  # SQLite's open mode controls creation.
    except OSError as exc:
        raise StorageError(f"Cannot inspect database path: {exc}") from exc
    if not stat.S_ISREG(metadata.st_mode):
        raise StorageError("The database must be a regular file")
    # Another name could be inside the scan root or use a different journal.
    if (write or root is not None) and metadata.st_nlink > 1:
        raise StorageError("Cannot write a database with multiple hard links")
    return path


def validate_location(db: Path, root: Path) -> None:
    """Keep both the database and its journals out of the inventory."""
    _database_path(db, root=root)


def _create_v1(conn: sqlite3.Connection) -> None:
    # Separate execute calls keep initialization inside the first write transaction.
    conn.execute("""
        CREATE TABLE snapshots (
            id INTEGER PRIMARY KEY,
            root TEXT NOT NULL,
            captured_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE files (
            snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
            path TEXT NOT NULL,
            size INTEGER NOT NULL CHECK (size >= 0),
            sha256 TEXT NOT NULL,
            PRIMARY KEY (snapshot_id, path)
        ) WITHOUT ROWID
    """)
    conn.execute(f"PRAGMA application_id = {_APPLICATION_ID}")


def _check_schema(conn: sqlite3.Connection, version: int) -> None:
    """Reject mismatched version markers before interpreting or pruning data."""
    expected = {
        "snapshots": {"id": 1, "root": 0, "captured_at": 0},
        "files": {"snapshot_id": 1, "path": 2, "size": 0, "sha256": 0},
    }
    if version >= 2:
        expected["snapshots"]["policy"] = 0
    if version >= 3:
        expected["files"]["stamp"] = 0
    for table, columns in expected.items():
        actual = {row[1]: row[5] for row in conn.execute(f"PRAGMA table_info({table})")}
        if columns != actual:
            raise StorageError("Invalid TreeLedger database schema")


def _prepare(conn: sqlite3.Connection, *, append: bool, allow_empty: bool) -> int:
    app_id = conn.execute("PRAGMA application_id").fetchone()[0]
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if app_id == _APPLICATION_ID:
        if not 1 <= version <= _VERSION:
            raise StorageError(f"Unsupported TreeLedger database version: {version}")
        _check_schema(conn, version)
        if not append or version == _VERSION:
            return version
    else:
        if app_id or version or conn.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
            raise StorageError("Not a TreeLedger database")
        if not append:
            if allow_empty:
                return 0  # A concurrent first writer may not have committed yet.
            raise StorageError("Not a TreeLedger database")
        _create_v1(conn)
        version = 1

    # Upgrade inside the write transaction so a failed append rolls back DDL too.
    if version < 2:
        conn.execute("ALTER TABLE snapshots ADD COLUMN policy TEXT NOT NULL "
                     f"DEFAULT '{_DEFAULT_POLICY}'")
    if version < 3:
        conn.execute("ALTER TABLE files ADD COLUMN stamp TEXT")
        conn.execute("CREATE INDEX snapshots_root_id ON snapshots(root, id)")
    conn.execute(f"PRAGMA user_version = {_VERSION}")
    return _VERSION


@contextmanager
def _database(
    db: Path, *, mode: Literal["ro", "rw", "rwc"] = "ro", root: Path | None = None,
    allow_empty: bool = False,
) -> Iterator[tuple[sqlite3.Connection, int]]:
    """Append can create/upgrade. Prune requires an existing recognized database."""
    write = mode != "ro"
    # as_uri escapes '?' and '#' in real filenames before adding SQLite options.
    uri = _database_path(db, root=root, write=write).as_uri() + f"?mode={mode}"
    try:
        with closing(sqlite3.connect(uri, uri=True)) as conn, conn:
            conn.execute("PRAGMA trusted_schema = OFF")
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            version = _prepare(conn, append=mode == "rwc", allow_empty=allow_empty)
            yield conn, version
    except (sqlite3.Error, ValueError, OverflowError) as exc:
        raise StorageError(f"Snapshot database error: {exc}") from exc


def _encode_stamp(stamp: FileStamp | None) -> str | None:
    if stamp is None:
        return None
    return json.dumps([stamp.mtime_ns, stamp.ctime_ns, stamp.device, stamp.inode],
                      separators=(",", ":"))


def _decode_stamp(value: str | None) -> FileStamp | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 128:
        raise StorageError("Invalid stored file stamp")
    fields = json.loads(value)
    if not isinstance(fields, list) or len(fields) != 4:
        raise StorageError("Invalid stored file stamp")
    return FileStamp(*fields)


def save_snapshot(db: Path, snapshot: Snapshot) -> int:
    """Append the header and every file in one transaction, returning its ID."""
    return _append(db, snapshot, root=Path(snapshot.root))


def import_snapshot(db: Path, snapshot: Snapshot) -> int:
    """A foreign root is descriptive only. Never import local cache evidence."""
    return _append(db, snapshot, root=None)


def _append(db: Path, snapshot: Snapshot, *, root: Path | None) -> int:
    with _database(db, mode="rwc", root=root) as (conn, _):
        # SQLite normally chooses a random unused ID after the largest ROWID.
        last = conn.execute("SELECT MAX(id) FROM snapshots").fetchone()[0]
        if last == 2**63 - 1:
            raise StorageError("No snapshot IDs remaining")
        row = conn.execute(
            "INSERT INTO snapshots(root, captured_at, policy) VALUES (?, ?, ?)",
            (snapshot.root, snapshot.captured_at, snapshot.policy.to_json()),
        )
        snapshot_id = row.lastrowid
        if row.rowcount != 1 or snapshot_id is None or snapshot_id <= 0:
            raise StorageError("Failed to append snapshot header")
        files = conn.executemany(
            "INSERT INTO files(snapshot_id, path, size, sha256, stamp) VALUES (?, ?, ?, ?, ?)",
            ((snapshot_id, f.path, f.size, f.sha256,
              _encode_stamp(f.stamp) if root is not None else None)
             for f in snapshot.entries),
        )
        if files.rowcount != len(snapshot.entries):
            raise StorageError("Incomplete snapshot file insert")
        return snapshot_id


def _policy_column(version: int) -> str:
    # Read-only operations must not upgrade the database or mask bad v2 data.
    return "s.policy" if version >= 2 else f"'{_DEFAULT_POLICY}'"


class _ByteTotal:
    """Accumulate in Python and return decimal text to avoid SQLite INTEGER overflow."""

    def __init__(self) -> None:
        self.total = 0

    def step(self, size: int | None) -> None:
        if size is not None:  # NULL on the empty side of a LEFT JOIN.
            if type(size) is not int or size < 0:
                raise ValueError("invalid stored size")
            self.total += size

    def finalize(self) -> str:
        return str(self.total)


def list_snapshots(db: Path) -> tuple[SnapshotInfo, ...]:
    """Read summary rows in ID order, including snapshots with no files."""
    with _database(db) as (conn, version):
        conn.create_aggregate("byte_total", 1, _ByteTotal)
        rows = conn.execute(f"""
            SELECT s.id, s.root, s.captured_at, COUNT(f.path), byte_total(f.size),
                   {_policy_column(version)}
            FROM snapshots AS s LEFT JOIN files AS f ON f.snapshot_id = s.id
            GROUP BY s.id ORDER BY s.id
        """)
        return tuple(
            SnapshotInfo(*fields, int(total), ScanPolicy.from_json(policy))
            for *fields, total, policy in rows
        )


def _check_id(snapshot_id: int) -> None:
    if type(snapshot_id) is not int or not 0 < snapshot_id < 2**63:
        raise StorageError("Expected a positive 64-bit snapshot ID")


def load_snapshot(db: Path, snapshot_id: int) -> Snapshot:
    """Load an immutable inventory without accessing the original directory."""
    _check_id(snapshot_id)
    with _database(db) as (conn, version):
        return _load(conn, version, snapshot_id)


def load_pair(db: Path, old: int, new: int) -> tuple[Snapshot, Snapshot]:
    """Read both sides of a comparison from one consistent view during prune."""
    _check_id(old)
    _check_id(new)
    with _database(db) as (conn, version):
        first = _load(conn, version, old)
        return first, first if old == new else _load(conn, version, new)


def _load(conn: sqlite3.Connection, version: int, snapshot_id: int) -> Snapshot:
    header = conn.execute(
        f"SELECT root, captured_at, {_policy_column(version)} FROM snapshots AS s WHERE id = ?",
        (snapshot_id,),
    ).fetchone()
    if header is None:
        raise StorageError(f"Snapshot {snapshot_id} not found")
    root, captured_at, policy = header
    stamp = "stamp" if version >= 3 else "NULL"
    rows = conn.execute(
        f"SELECT path, size, sha256, {stamp} FROM files WHERE snapshot_id = ? ORDER BY path",
        (snapshot_id,),
    )
    entries = tuple(FileEntry(*fields, stamp=_decode_stamp(value)) for *fields, value in rows)
    return Snapshot(root, captured_at, entries, ScanPolicy.from_json(policy))


def load_baseline(db: Path, root: Path, policy: ScanPolicy) -> Snapshot | None:
    """Select and read the latest matching inventory in one short read transaction."""
    path = _database_path(db, root=root)
    if not path.exists():
        return None
    with _database(path, allow_empty=True) as (conn, version):
        if version < 3:  # No local file stamps in earlier versions.
            return None
        rows = conn.execute(
            "SELECT id, policy FROM snapshots WHERE root = ? ORDER BY id DESC",
            (str(_resolve(root)),),
        )
        for snapshot_id, stored in rows:
            _check_id(snapshot_id)
            if ScanPolicy.from_json(stored) == policy:
                return _load(conn, version, snapshot_id)
        return None


def prune_snapshots(db: Path, keep_last: int, *, dry_run: bool = False) -> tuple[int, ...]:
    """Delete all but the newest N IDs across the database, or preview those IDs."""
    if type(keep_last) is not int or not 0 < keep_last < 2**63:
        raise StorageError("Expected a positive 64-bit retention count")
    if type(dry_run) is not bool:
        raise StorageError("Expected a boolean dry_run")
    with _database(db, mode="ro" if dry_run else "rw") as (conn, _):
        # Select and delete under the same write lock. Always retain the highest ID.
        rows = conn.execute(
            "SELECT id FROM snapshots ORDER BY id DESC LIMIT -1 OFFSET ?", (keep_last,),
        )
        ids = tuple(reversed([row[0] for row in rows]))
        for number in ids:
            _check_id(number)
        if ids and not dry_run:
            conn.execute("DELETE FROM files WHERE snapshot_id <= ?", (ids[-1],))
            deleted = conn.execute("DELETE FROM snapshots WHERE id <= ?", (ids[-1],))
            if deleted.rowcount != len(ids) or conn.execute(
                "SELECT 1 FROM files WHERE snapshot_id <= ? LIMIT 1", (ids[-1],)
            ).fetchone():
                raise StorageError("Incomplete snapshot deletion")
        return ids

"""Immutable records shared by scanning, persistence and comparison."""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import PurePosixPath
import re

from .policy import ScanPolicy


def _check_path(value: str, *, absolute: bool) -> None:
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("expected a non-empty path without NUL bytes")
    # Reject surrogate-escaped bytes before passing a name to SQLite or JSON.
    value.encode("utf-8")
    path = PurePosixPath(value)
    if (
        path.is_absolute() != absolute
        or not path.parts
        or ".." in path.parts
        or str(path) != value
        or path.anchor == "//"
    ):
        kind = "absolute root" if absolute else "relative file"
        raise ValueError(f"expected a canonical {kind} path")


def _check_header(root: str, captured_at: str) -> None:
    _check_path(root, absolute=True)
    if not isinstance(captured_at, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
        r"(?:\.[0-9]{1,6})?(?:Z|\+00:00)",
        captured_at,
    ):
        raise ValueError("expected an ISO 8601 UTC timestamp")
    datetime.fromisoformat(captured_at)  # Check that the calendar date and time exist.


@dataclass(frozen=True, slots=True)
class FileStamp:
    """Local cache evidence. Never part of content equality or portable data."""

    mtime_ns: int
    ctime_ns: int
    device: int
    inode: int

    def __post_init__(self) -> None:
        # Linux inode numbers may exceed the signed SQLite INTEGER range.
        for value in (self.device, self.inode):
            if type(value) is not int or not 0 <= value < 2**64:
                raise ValueError("invalid file identity")
        for value in (self.mtime_ns, self.ctime_ns):
            if type(value) is not int or not -(2**63) <= value < 2**64:
                raise ValueError("invalid file timestamp")


@dataclass(frozen=True, slots=True)
class FileEntry:
    """One regular file, identified by its exact relative POSIX path."""

    path: str
    size: int
    sha256: str
    stamp: FileStamp | None = field(default=None, compare=False, repr=False, kw_only=True)

    def __post_init__(self) -> None:
        _check_path(self.path, absolute=False)
        if type(self.size) is not int or not 0 <= self.size < 2**63:
            raise ValueError("expected a non-negative 64-bit file size")
        if not isinstance(self.sha256, str) or not re.fullmatch("[0-9a-f]{64}", self.sha256):
            raise ValueError("expected a lowercase SHA-256 digest")
        if self.stamp is not None and not isinstance(self.stamp, FileStamp):
            raise ValueError("expected a local file stamp")


@dataclass(frozen=True, slots=True)
class Snapshot:
    """A complete inventory, in strictly increasing path order."""

    root: str
    captured_at: str
    entries: tuple[FileEntry, ...]
    policy: ScanPolicy = ScanPolicy()

    def __post_init__(self) -> None:
        _check_header(self.root, self.captured_at)
        if not isinstance(self.policy, ScanPolicy):
            raise ValueError("expected a scan policy")
        if not isinstance(self.entries, tuple):
            raise ValueError("expected entries to be a tuple")
        previous = ""
        for entry in self.entries:
            if not isinstance(entry, FileEntry) or entry.path <= previous:
                raise ValueError("expected unique file entries sorted by path")
            previous = entry.path


@dataclass(frozen=True, slots=True)
class SnapshotInfo:
    """One history row, without loading the full inventory."""

    id: int
    root: str
    captured_at: str
    file_count: int
    total_bytes: int
    policy: ScanPolicy = ScanPolicy()

    def __post_init__(self) -> None:
        _check_header(self.root, self.captured_at)
        if not isinstance(self.policy, ScanPolicy):
            raise ValueError("expected a scan policy")
        if type(self.id) is not int or self.id <= 0:
            raise ValueError("expected a positive snapshot ID")
        for count in (self.file_count, self.total_bytes):
            if type(count) is not int or count < 0:
                raise ValueError("expected non-negative integer totals")

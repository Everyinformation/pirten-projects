"""Build a complete inventory of a local Linux directory."""

from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import stat

from .errors import ScanError
from .models import FileEntry, FileStamp, Snapshot
from .policy import ScanPolicy


_BLOCK_SIZE = 1024 * 1024


def _state(info: os.stat_result) -> tuple[int, ...]:
    # Reading a file may change its access time. Ignore that timestamp.
    return (
        info.st_dev, info.st_ino, info.st_mode, info.st_size,
        info.st_mtime_ns, info.st_ctime_ns,
    )


def _read_file(fd: int, path: str, size: int) -> str:
    digest = hashlib.sha256()
    count = 0
    while block := os.read(fd, _BLOCK_SIZE):
        count += len(block)
        if count > size:
            raise ScanError(f"file grew during scan: {path!r}")
        digest.update(block)
    if count != size:
        raise ScanError(f"short read during scan: {path!r}")
    return digest.hexdigest()


def _inventory_file(
    fd: int, path: str, info: os.stat_result, previous: FileEntry | None,
) -> FileEntry:
    try:
        stamp = FileStamp(info.st_mtime_ns, info.st_ctime_ns, info.st_dev, info.st_ino)
    except ValueError:
        # Some filesystems can represent dates beyond our cache format.
        # Never truncate the timestamp or reuse a digest without a valid stamp.
        stamp = None
    if (stamp is not None and previous is not None
            and previous.size == info.st_size and previous.stamp == stamp):
        return previous
    return FileEntry(path, info.st_size, _read_file(fd, path, info.st_size), stamp=stamp)


def _visit(
    parent: int | None,
    name: str,
    path: str,
    entries: list[FileEntry],
    policy: ScanPolicy,
    baseline: dict[str, FileEntry],
    *,
    canonical_root: str | None = None,
) -> None:
    """Use the open parent directory for lookups, including the final recheck."""
    label = path or name
    try:
        name.encode("utf-8")
        before = os.stat(name, dir_fd=parent, follow_symlinks=False)
        directory = stat.S_ISDIR(before.st_mode)
        if not path and not directory:
            raise ScanError(f"expected a directory, excluding symbolic links: {label!r}")
        if not directory and not stat.S_ISREG(before.st_mode):
            return
        # Match only descendants. Excluded subtrees must never be opened.
        if path and policy.excludes(path, is_dir=directory):
            return

        # A replacement symlink must not be followed, nor a FIFO block the scan.
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY
        if directory:
            flags |= os.O_DIRECTORY
        # At the root, check the caller's path against the directory opened
        # by its recorded name. An ancestor symlink may have been redirected.
        fd = os.open(canonical_root or name, flags, dir_fd=parent)
        try:
            if _state(before) != _state(os.fstat(fd)):
                raise ScanError(f"entry changed before reading: {label!r}")
            if directory:
                for child in os.listdir(fd):
                    relative = f"{path}/{child}" if path else child
                    _visit(fd, child, relative, entries, policy, baseline)
            else:
                entries.append(_inventory_file(fd, path, before, baseline.get(path)))
            after = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if _state(before) != _state(after) or _state(before) != _state(os.fstat(fd)):
                raise ScanError(f"entry changed during scan: {label!r}")
        finally:
            os.close(fd)
    except (OSError, ValueError) as exc:
        raise ScanError(f"cannot scan {label!r}: {exc}") from exc


def scan(
    root: Path, policy: ScanPolicy = ScanPolicy(), *, baseline: Snapshot | None = None,
) -> Snapshot:
    """Return a complete inventory for this policy or fail the whole scan."""
    if not isinstance(policy, ScanPolicy):
        raise ScanError("expected a scan policy")
    if baseline is not None and not isinstance(baseline, Snapshot):
        raise ScanError("expected a baseline snapshot")
    captured_at = datetime.now(timezone.utc).isoformat()
    entries: list[FileEntry] = []
    try:
        raw = os.fspath(root)
        if not isinstance(raw, str) or not raw:
            raise ScanError("expected a non-empty text directory path")
        # Remove trailing slashes and /. which would make lstat follow a link.
        name = str(Path(raw))
        canonical = os.path.realpath(name, strict=True)
        cached = {}
        if baseline is not None and baseline.root == canonical and baseline.policy == policy:
            cached = {entry.path: entry for entry in baseline.entries if entry.stamp is not None}
        # Keep the original final component so a symlink root is rejected.
        _visit(None, name, "", entries, policy, cached, canonical_root=canonical)
        entries.sort(key=lambda entry: entry.path)
        return Snapshot(canonical, captured_at, tuple(entries), policy)
    except (OSError, TypeError, ValueError, RecursionError) as exc:
        raise ScanError(f"cannot scan {str(root)!r}: {exc}") from exc

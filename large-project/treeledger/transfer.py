"""Read and publish portable manifests without overwriting existing files."""

import os
from pathlib import Path
import stat
import sys
import tempfile

from . import interchange
from .interchange import InterchangeError
from .storage import database_files, import_snapshot, load_snapshot


def _check_stream(db: Path, stream) -> None:
    """Redirection can connect standard input or output to a SQLite file."""
    if stream is None or getattr(stream, "closed", False):
        raise InterchangeError("snapshot stream is unavailable")
    try:
        fd = stream.fileno()
    except (AttributeError, OSError):
        return  # StringIO and other embedded streams have no descriptor.
    info = os.fstat(fd)
    if stat.S_ISREG(info.st_mode):
        for reserved in database_files(db):
            try:
                if os.path.samestat(info, reserved.stat()):
                    raise InterchangeError("snapshot stream conflicts with database files")
            except FileNotFoundError:
                pass


def _check_document_path(db: Path, document: Path) -> Path:
    """Keep SQLite from reusing a manifest as a journal, even through aliases."""
    try:
        path = document.parent.resolve(strict=True) / document.name
        resolved = path.resolve()
    except (RuntimeError, ValueError) as exc:
        raise InterchangeError("cannot resolve snapshot path") from exc
    for reserved in database_files(db):
        if reserved in (path, resolved):
            raise InterchangeError("snapshot path conflicts with database files")
        try:
            if reserved.samefile(path):
                raise InterchangeError("snapshot path aliases a database file")
        except FileNotFoundError:
            pass
    return path


def _read_document(db: Path, source: Path | None) -> str:
    if source is None:
        # Embedded callers may provide a StringIO without a binary stream.
        stream = getattr(sys.stdin, "buffer", sys.stdin)
        _check_stream(db, stream)
        data = stream.read()
        if isinstance(data, bytes):
            return data.decode("utf-8")
        if not isinstance(data, str):
            raise InterchangeError("cannot read snapshot input")
        return data
    if not stat.S_ISREG(source.stat().st_mode):
        raise InterchangeError("snapshot input must be a regular file")
    fd = os.open(source, os.O_RDONLY | os.O_NONBLOCK | os.O_NOCTTY)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise InterchangeError("snapshot input must be a regular file")
        with open(fd, "r", encoding="utf-8", closefd=False) as stream:
            return stream.read()
    finally:
        os.close(fd)


def read_snapshot(db: Path, source: Path | None) -> int:
    """Check every input record before creating or changing any database."""
    if source is not None:
        source = _check_document_path(db, source)
    try:
        snapshot = interchange.loads(_read_document(db, source))
    except UnicodeError:
        raise InterchangeError("snapshot input must be UTF-8") from None
    return import_snapshot(db, snapshot)


def write_snapshot(db: Path, snapshot_id: int, destination: Path | None) -> None:
    """Use an exclusive hard link to publish a complete, private file on Linux."""
    if destination is None:
        _check_stream(db, sys.stdout)
    else:
        destination = _check_document_path(db, destination)
    snapshot = load_snapshot(db, snapshot_id)
    document = interchange.dumps(snapshot)
    if destination is None:
        print(document)
        return
    with tempfile.NamedTemporaryFile(dir=destination.parent, mode="w", encoding="ascii") as temp:
        temp.write(document + "\n")
        temp.flush()
        os.link(temp.name, destination)

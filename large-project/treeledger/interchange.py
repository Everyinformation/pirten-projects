"""Versioned portable manifests. Paths are data and are never resolved here."""

from bisect import bisect_left
import json
from operator import attrgetter

from .errors import LedgerError
from .models import FileEntry, Snapshot
from .policy import ScanPolicy


class InterchangeError(LedgerError):
    """The document cannot represent a complete TreeLedger snapshot."""


def _check_tree(snapshot: Snapshot) -> None:
    """Check the same file and ancestor exclusions as a directory traversal."""
    entries = snapshot.entries
    path_key = attrgetter("path")
    for entry in snapshot.entries:
        if (snapshot.policy.excludes(entry.path, is_dir=False)
                or snapshot.policy.excludes_ancestor(entry.path)):
            raise InterchangeError("snapshot contains an excluded path")
        # Search for descendants directly. 'a!' can separate 'a' from 'a/b',
        # and copying every prefix of one deep path would take quadratic time.
        prefix = entry.path + "/"
        i = bisect_left(entries, prefix, key=path_key)
        if i < len(entries) and entries[i].path.startswith(prefix):
            raise InterchangeError("snapshot file is also a directory")


def dumps(snapshot: Snapshot) -> str:
    """Export one inventory, omitting local identity and digest cache evidence."""
    if not isinstance(snapshot, Snapshot):
        raise InterchangeError("expected a snapshot")
    _check_tree(snapshot)
    return json.dumps({
        "format": "treeledger",
        "version": 1,
        "root": snapshot.root,
        "captured_at": snapshot.captured_at,
        "policy": json.loads(snapshot.policy.to_json()),
        "entries": [
            {"path": entry.path, "size": entry.size, "sha256": entry.sha256}
            for entry in snapshot.entries
        ],
    }, separators=(",", ":"))


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise InterchangeError("duplicate field in snapshot JSON")
    return fields


def _reject_number(value: str) -> None:
    # There are no floating-point fields, including overflowed exponents.
    raise InterchangeError("snapshot JSON only accepts integer numbers")


def _entry(data: object) -> FileEntry:
    if not isinstance(data, dict) or data.keys() != {"path", "size", "sha256"}:
        raise InterchangeError("invalid snapshot entry fields")
    return FileEntry(data["path"], data["size"], data["sha256"])


def loads(text: str) -> Snapshot:
    """Validate the entire manifest before passing any records to storage."""
    if not isinstance(text, str):
        raise InterchangeError("expected snapshot JSON text")
    try:
        data = json.loads(
            text, object_pairs_hook=_unique_fields,
            parse_float=_reject_number, parse_constant=_reject_number,
        )
        if (
            not isinstance(data, dict)
            or data.keys() != {"format", "version", "root", "captured_at", "policy", "entries"}
            or data["format"] != "treeledger"
            or type(data["version"]) is not int
            or data["version"] != 1
            or not isinstance(data["entries"], list)
        ):
            raise InterchangeError("invalid or unsupported snapshot JSON format")
        policy = ScanPolicy.from_json(json.dumps(data["policy"]))
        entries = tuple(_entry(item) for item in data["entries"])
        snapshot = Snapshot(data["root"], data["captured_at"], entries, policy)
        _check_tree(snapshot)
        return snapshot
    except (ValueError, RecursionError):
        # Parser and validation errors may contain input fragments.
        raise InterchangeError("invalid snapshot JSON or inventory") from None

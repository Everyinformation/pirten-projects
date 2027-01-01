"""Compare inventories independently of their location or capture time."""

from dataclasses import dataclass
from typing import Literal

from .errors import PolicyError
from .models import Snapshot


@dataclass(frozen=True, slots=True)
class Change:
    kind: Literal["added", "modified", "removed"]
    path: str


@dataclass(frozen=True, slots=True)
class DiffReport:
    old: int
    new: int
    changes: tuple[Change, ...]


def compare(
    old: Snapshot, new: Snapshot, *, allow_policy_mismatch: bool = False,
) -> tuple[Change, ...]:
    """Merge two ordered inventories without building a path index."""
    if old.policy != new.policy and not allow_policy_mismatch:
        raise PolicyError("snapshot scan policies differ")
    left = iter(old.entries)
    right = iter(new.entries)
    before = next(left, None)
    after = next(right, None)
    changes = []
    while before is not None or after is not None:
        if before is not None and (after is None or before.path < after.path):
            changes.append(Change("removed", before.path))
            before = next(left, None)
        elif after is not None and (before is None or after.path < before.path):
            changes.append(Change("added", after.path))
            after = next(right, None)
        else:
            # A caller may attach extra metadata to a FileEntry subclass.
            if before.size != after.size or before.sha256 != after.sha256:
                changes.append(Change("modified", before.path))
            before = next(left, None)
            after = next(right, None)
    return tuple(changes)

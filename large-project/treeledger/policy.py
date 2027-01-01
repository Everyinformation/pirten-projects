"""Versioned exclusion rules. Matching never opens or resolves a user pattern."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
import json
from ntpath import splitdrive

from .errors import PolicyError


def _normalize(rules: tuple[str, ...], *, directories: bool) -> tuple[str, ...]:
    field = "exclude_dirs" if directories else "exclude"
    if not isinstance(rules, tuple):
        raise PolicyError(f"{field} must be a tuple of patterns")
    normalized = set()
    for index, rule in enumerate(rules, 1):
        label = f"{field} rule {index}"
        if not isinstance(rule, str) or not rule.strip():
            raise PolicyError(f"{label} must be a non-empty string")
        if directories:
            rule = rule.removesuffix("/")
        if rule.startswith("!"):
            raise PolicyError(f"{label} cannot negate another exclusion")
        if (
            "\\" in rule
            or splitdrive(rule)[0]
            or any(not part.strip() or part in (".", "..") for part in rule.split("/"))
            or any(not char.isprintable() for char in rule)
        ):
            raise PolicyError(f"{label} must be a relative POSIX glob without . or .. segments")
        normalized.add(rule)
    return tuple(sorted(normalized))


def _matches(pattern: str, parts: list[str], *, any_prefix: bool = False) -> bool:
    """Match the whole path, or any nonempty prefix when checking ancestors."""
    if "/" not in pattern:
        if any_prefix:
            return any(fnmatchcase(name, pattern) for name in parts)
        return fnmatchcase(parts[-1], pattern)
    tokens = pattern.split("/")
    if "**" not in tokens:
        length_matches = len(tokens) <= len(parts) if any_prefix else len(tokens) == len(parts)
        return length_matches and all(
            fnmatchcase(name, token) for name, token in zip(parts, tokens)
        )

    # reachable[i] means the pattern prefix matched exactly i path components.
    # A whole ** component can keep that length or consume any remaining prefix.
    reachable = [True] + [False] * len(parts)
    for token in tokens:
        if token == "**":
            for i in range(1, len(reachable)):
                reachable[i] = reachable[i] or reachable[i - 1]
        else:
            reachable = [False] + [
                reachable[i] and fnmatchcase(name, token)
                for i, name in enumerate(parts)
            ]
    # Never match the root itself, even when every token is **.
    return any(reachable[1:]) if any_prefix else reachable[-1]


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise PolicyError("duplicate field in stored scan policy")
    return result


@dataclass(frozen=True, slots=True)
class ScanPolicy:
    """Canonical effective filter, independent of the source of each rule."""

    exclude: tuple[str, ...] = ()
    exclude_dirs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "exclude", _normalize(self.exclude, directories=False))
        object.__setattr__(self, "exclude_dirs", _normalize(self.exclude_dirs, directories=True))

    def excludes(self, path: str, *, is_dir: bool) -> bool:
        """Test one relative entry. The scanner prunes excluded ancestors."""
        patterns = self.exclude_dirs if is_dir else self.exclude
        if not patterns:
            return False
        parts = path.split("/")
        return any(_matches(pattern, parts) for pattern in patterns)

    def excludes_ancestor(self, path: str) -> bool:
        """Apply directory pruning to a manifest path in one pass per rule."""
        if not self.exclude_dirs or "/" not in path:
            return False
        ancestors = path.split("/")[:-1]
        return any(_matches(rule, ancestors, any_prefix=True) for rule in self.exclude_dirs)

    def to_json(self) -> str:
        return json.dumps(
            {"version": 1, "exclude": self.exclude, "exclude_dirs": self.exclude_dirs},
            separators=(",", ":"),
        )

    @classmethod
    def from_json(cls, value: str) -> "ScanPolicy":
        if not isinstance(value, str):
            raise PolicyError("expected scan policy JSON text")
        try:
            data = json.loads(value, object_pairs_hook=_unique_fields)
        except (ValueError, RecursionError) as exc:
            raise PolicyError("invalid stored scan policy JSON") from exc
        if (
            not isinstance(data, dict)
            or data.keys() != {"version", "exclude", "exclude_dirs"}
            or type(data["version"]) is not int
            or data["version"] != 1
            or not isinstance(data["exclude"], list)
            or not isinstance(data["exclude_dirs"], list)
        ):
            raise PolicyError("invalid or unsupported stored scan policy")
        return cls(tuple(data["exclude"]), tuple(data["exclude_dirs"]))

"""Read an explicit TOML scan configuration and combine it with CLI rules."""

from collections.abc import Sequence
import os
from pathlib import Path
import stat
import tomllib

from .errors import PolicyError
from .policy import ScanPolicy


def _open_config(path: str, flags: int) -> int:
    # Check the actual opened file below. A FIFO must not wait for a writer.
    return os.open(path, flags | os.O_NONBLOCK | os.O_NOCTTY)


def _read_config(path: Path) -> dict[str, list[str]]:
    try:
        with open(Path(path), "rb", opener=_open_config) as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise PolicyError("--config requires a regular file")
            try:
                document = tomllib.load(stream)
            except (ValueError, RecursionError):
                # TOML parser diagnostics can include parts of the input.
                raise PolicyError("invalid UTF-8 TOML in --config") from None
    except PolicyError:
        raise  # PolicyError is also a ValueError. Keep the specific diagnostic.
    except (OSError, TypeError, ValueError) as exc:
        raise PolicyError("cannot read --config file") from exc

    if document.keys() != {"scan"} or not isinstance(document["scan"], dict):
        raise PolicyError("--config requires exactly one [scan] table")
    scan = document["scan"]
    if not scan or not scan.keys() <= {"exclude", "exclude_dirs"}:
        raise PolicyError("[scan] must contain only exclude and/or exclude_dirs")
    for key, rules in scan.items():
        if not isinstance(rules, list) or not all(isinstance(rule, str) for rule in rules):
            raise PolicyError(f"[scan].{key} must be an array of strings")
    return scan


def load_policy(
    config: Path | None = None,
    *,
    exclude: Sequence[str] = (),
    exclude_dirs: Sequence[str] = (),
) -> ScanPolicy:
    """Combine both sources before canonicalization so no rule is overridden."""
    for rules in (exclude, exclude_dirs):
        if not isinstance(rules, Sequence) or isinstance(rules, (str, bytes, bytearray)):
            raise PolicyError("CLI exclusions must be sequences of patterns")
    scan = {} if config is None else _read_config(config)
    return ScanPolicy(
        exclude=(*scan.get("exclude", ()), *exclude),
        exclude_dirs=(*scan.get("exclude_dirs", ()), *exclude_dirs),
    )

"""Parse, compare and audit .env assignments and mask values for display."""

import argparse
import json
import re
import sys
from collections import ChainMap
from pathlib import Path
from typing import Mapping, Optional


_MAX_EXPANSION_GROWTH = 16 * 1024 * 1024
_VARIABLE = r"\$(?:\{([A-Za-z_][A-Za-z0-9_]*)\}|([A-Za-z_][A-Za-z0-9_]*))"
_VALUE_TOKENS = {
    None: re.compile(r"\\.|" + _VARIABLE),
    "'": re.compile(r"\\.|'"),
    '"': re.compile(r'\\.|"|' + _VARIABLE),
}
_ESCAPES = {
    None: {"$": "$", "#": "#"},
    "'": {"'": "'", "\\": "\\"},
    '"': {'"': '"', "\\": "\\", "$": "$", "n": "\n", "r": "\r", "t": "\t"},
}
_EXPORT_PREFIX = re.compile(r"^export\s+")
_VALID_KEY = re.compile(r"[A-Z_][A-Z0-9_]*")
_PLACEHOLDER = re.compile(
    r"change[ _-]?me|replace[ _-]?me|example|x{3,}|todo|placeholder|dummy",
    re.IGNORECASE,
)


class EnvDict(dict):
    """Ordered assignments with one entry in duplicates per overwritten key."""

    def __init__(self):
        super().__init__()
        self.duplicates = []


def _parse_value(
    raw: str, line_number: int, variables: Mapping[str, str], remaining: int
) -> tuple[str, int]:
    value = raw.lstrip()
    quote = value[0] if value.startswith(("'", '"')) else None
    if quote is None:
        # Keep the space after '=' when distinguishing '= #comment' from '=#value'.
        if "#" in raw:
            raw = re.split(r"\s#", raw, maxsplit=1)[0]
        value = raw.strip()
        if "\\" not in value and "$" not in value:
            return value, remaining

    # Copy literal spans intact. Only scan the source, never the replacement text.
    escapes = _ESCAPES[quote]
    parts = []
    start = 1 if quote else 0
    for match in _VALUE_TOKENS[quote].finditer(value, start):
        if start < match.start():
            parts.append(value[start:match.start()])
        token = match[0]
        start = match.end()
        if token == quote:
            tail = value[start:].lstrip()
            if tail and not tail.startswith("#"):
                raise ValueError(f"line {line_number}: unexpected text after quote")
            return "".join(parts), remaining
        if token[0] == "\\":
            parts.append(escapes.get(token[1], token))
        else:
            replacement = variables.get(match[1] or match[2], token)
            # Bound repeated doubling before allocating the joined value.
            remaining -= max(0, len(replacement) - len(token))
            if remaining < 0:
                raise ValueError(f"line {line_number}: variable expansion limit exceeded")
            parts.append(replacement)

    if quote:
        raise ValueError(f"line {line_number}: unclosed quote")
    parts.append(value[start:])
    return "".join(parts), remaining


def parse_env(text: str, environ: Optional[Mapping[str, str]] = None) -> EnvDict:
    """Return the last value for each key, in order of first appearance.

    Expand $VAR and ${VAR} once in unquoted and double-quoted values.
    Earlier assignments take precedence over the supplied environ mapping.
    Unknown references stay literal. No process environment is read implicitly.
    Excessive cumulative growth from replacements raises ValueError.
    """
    result = EnvDict()
    variables = ChainMap(result, environ) if environ is not None else result
    remaining = _MAX_EXPANSION_GROWTH
    # Unicode separators inside a value must not turn its contents into key names.
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    for line_number, line in enumerate(text.split("\n"), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue

        key, separator, raw = line.partition("=")
        if not separator:
            raise ValueError(f"line {line_number}: missing '='")
        key = _EXPORT_PREFIX.sub("", key.strip())
        if not key:
            raise ValueError(f"line {line_number}: empty key")

        value, remaining = _parse_value(raw, line_number, variables, remaining)
        if key in result:
            result.duplicates.append(key)
        result[key] = value

    return result


def diff_env(a: Mapping[str, str], b: Mapping[str, str]) -> dict[str, list[str]]:
    """Compare a to b and return sorted key names only, grouped by status."""
    changed = []
    unchanged = []
    for key in sorted(a.keys() & b.keys()):
        if a[key] == b[key]:
            unchanged.append(key)
        else:
            changed.append(key)

    return {
        "added": sorted(b.keys() - a.keys()),
        "removed": sorted(a.keys() - b.keys()),
        "changed": changed,
        "unchanged": unchanged,
    }


def mask_value(v: str) -> str:
    """Show only safe, visible endpoints of values longer than four characters."""
    if not v:
        return ""
    if len(v) <= 4 or any(c.isspace() or not c.isprintable() for c in (v[0], v[-1])):
        return "***"
    return f"{v[0]}***{v[-1]}"


def audit_env(env: Mapping[str, str]) -> list[dict[str, str]]:
    """Report each issue once per key in input order, without including values.

    Check the final value after trimming whitespace. Placeholder matching is
    case-insensitive and applies to the entire value.
    """
    issues = []
    duplicates = set(getattr(env, "duplicates", ()))
    for key, value in env.items():
        value = value.strip()
        if not value:
            issues.append({"key": key, "type": "empty"})
        elif _PLACEHOLDER.fullmatch(value):
            issues.append({"key": key, "type": "placeholder"})
        if not _VALID_KEY.fullmatch(key):
            issues.append({"key": key, "type": "invalid_key"})
        if key in duplicates:
            issues.append({"key": key, "type": "duplicate"})
    return issues


def _read_env(
    filename: str, parser: argparse.ArgumentParser, *, allow_stdin: bool = False
) -> EnvDict:
    try:
        if allow_stdin and filename == "-":
            # Decode piped bytes strictly, even when stdin uses surrogateescape.
            stream = getattr(sys.stdin, "buffer", sys.stdin)
            data = stream.read()
        else:
            data = Path(filename).read_bytes()
        text = data.decode("utf-8") if isinstance(data, bytes) else data

        # Reject ASCII control characters other than tab, LF and CR.
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", text):
            raise ValueError("binary input: unexpected control character")
        return parse_env(text)
    except OSError as exc:
        parser.error(f"{filename}: {exc.strerror}")
    except UnicodeDecodeError:
        parser.error(f"{filename}: invalid UTF-8")
    except ValueError as exc:
        parser.error(f"{filename}: {exc}")


def _print_check(env: EnvDict, as_json: bool) -> bool:
    """Print the check report and return whether there are audit issues."""
    duplicates = list(dict.fromkeys(env.duplicates))
    issues = [
        {**issue, "masked_value": mask_value(env[issue["key"]])}
        for issue in audit_env(env)
    ]
    if as_json:
        print(json.dumps({"keys": len(env), "duplicates": duplicates, "issues": issues}))
    else:
        print(f"keys: {len(env)}")
        names = f" ({', '.join(duplicates)})" if duplicates else ""
        print(f"duplicates: {len(duplicates)}{names}")
        print(f"issues: {len(issues)}")
        for issue in issues:
            print(f"  {issue['type']} {issue['key']}={issue['masked_value']}")
    return bool(issues)


def _print_diff(a: EnvDict, b: EnvDict, as_json: bool) -> bool:
    """Print the diff report and return whether any keys differ."""
    changes = diff_env(a, b)
    report = {name: changes[name] for name in ("added", "removed", "changed")}
    if as_json:
        print(json.dumps(report))
    else:
        for status, keys in report.items():
            print(f"{status}:", *keys)
    return any(report.values())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check or compare .env files.")
    commands = parser.add_subparsers(dest="command", required=True)

    check = commands.add_parser("check", help="Report duplicate keys and audit issues.")
    check.add_argument(
        "file", metavar="FILE",
        help="Path to a .env file, or - to read standard input.",
    )

    diff = commands.add_parser("diff", help="List added, removed and changed keys.")
    diff.add_argument("a", metavar="A")
    diff.add_argument("b", metavar="B")

    for command in (parser, check, diff):
        default = False if command is parser else argparse.SUPPRESS
        command.add_argument(
            "--json", action="store_true", help="Print the report as JSON.",
            default=default,
        )
        command.add_argument(
            "--strict", action="store_true", default=default,
            help="Exit with code 1 for audit issues (check) or differences (diff).",
        )

    args = parser.parse_args(argv)
    if args.command == "check":
        env = _read_env(args.file, check, allow_stdin=True)
        has_findings = _print_check(env, args.json)
    else:
        a = _read_env(args.a, diff)
        b = _read_env(args.b, diff)
        has_findings = _print_diff(a, b, args.json)
    return 1 if args.strict and has_findings else 0


if __name__ == "__main__":
    raise SystemExit(main())

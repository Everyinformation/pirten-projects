"""Command-line adapter for the TreeLedger inventory workflow."""

import argparse
from collections.abc import Mapping, Sequence
from pathlib import Path
import sys

from . import __version__
from .config import load_policy
from .diff import DiffReport, compare
from .errors import LedgerError, PolicyError
from .reports import Reporter, available_reporters, quote_path, render, single_line
from .scanner import scan
from .storage import (
    list_snapshots, load_baseline, load_pair, prune_snapshots, save_snapshot, validate_location,
)
from .transfer import read_snapshot, write_snapshot


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str):
        super().error(single_line(message))


def _path(value: str) -> Path:
    if not value or "\x00" in value:
        raise argparse.ArgumentTypeError("expected a non-empty filesystem path")
    return Path(value)


def _positive_number(value: str) -> int:
    digits = value.lstrip("0")
    if 1 <= len(digits) <= 19 and digits.isascii() and digits.isdecimal():
        number = int(digits)
        if 0 < number < 2**63:
            return number
    raise argparse.ArgumentTypeError("expected a positive 64-bit integer")


def _document_path(value: str) -> Path | None:
    return None if value == "-" else _path(value)


def _parser(formats: Mapping[str, Reporter]) -> argparse.ArgumentParser:
    parser = _ArgumentParser(
        prog="treeledger",
        description="Record and compare local directory inventories.",
        allow_abbrev=False,
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--db", type=_path, required=True, help="SQLite file outside the scanned tree")
    commands = parser.add_subparsers(dest="command", required=True)
    capture = commands.add_parser(
        "capture", allow_abbrev=False, help="save a directory snapshot and print its ID",
    )
    capture.add_argument("root", type=_path, help="directory to scan")
    capture.add_argument(
        "--incremental", action="store_true",
        help="reuse digests from the latest matching local inventory when file state agrees",
    )
    capture.add_argument(
        "--config", type=_path, action="append", default=[], metavar="FILE",
        help="load a TOML file with a [scan] table (at most once)",
    )
    capture.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="exclude matching files, in addition to configured rules (repeatable)",
    )
    capture.add_argument(
        "--exclude-dir", action="append", default=[], metavar="GLOB",
        help="prune matching directories and their contents (repeatable)",
    )
    history = commands.add_parser(
        "history", allow_abbrev=False, help="list saved snapshots in ID order",
    )
    history.add_argument(
        "--show-policy", action="store_true", help="append the effective policy as JSON",
    )
    diff = commands.add_parser(
        "diff",
        allow_abbrev=False,
        help="compare two saved snapshots",
        description="Exit 0 if identical, 1 if different, or 2 on error.",
    )
    diff.add_argument("old", type=_positive_number, help="baseline snapshot ID")
    diff.add_argument("new", type=_positive_number, help="target snapshot ID")
    diff.add_argument("--format", choices=sorted(formats), default="text")
    diff.add_argument(
        "--allow-policy-mismatch", action="store_true",
        help="compare saved entries even if different filtering rules were applied",
    )
    prune = commands.add_parser(
        "prune", allow_abbrev=False, help="delete older snapshots across all roots",
    )
    prune.add_argument("--keep-last", type=_positive_number, action="append", required=True, metavar="N",
                       help="retain the newest N IDs in the database (at least 1)")
    prune.add_argument("--dry-run", action="store_true", help="only list IDs that would be deleted")
    export = commands.add_parser(
        "export", allow_abbrev=False, help="export one portable JSON snapshot",
    )
    export.add_argument("id", type=_positive_number, help="snapshot ID")
    export.add_argument("file", nargs="?", type=_document_path, metavar="FILE",
                        help="new file to create (default or - for stdout)")
    ingest = commands.add_parser(
        "import", allow_abbrev=False, help="validate and append a JSON snapshot and print its ID",
    )
    ingest.add_argument("file", nargs="?", type=_document_path, metavar="FILE",
                        help="UTF-8 JSON file (default or - for stdin)")
    return parser


def _run(args: argparse.Namespace, formats: Mapping[str, Reporter]) -> int:
    if args.command == "prune":
        if len(args.keep_last) != 1:
            raise LedgerError("--keep-last may only be specified once")
        for number in prune_snapshots(args.db, args.keep_last[0], dry_run=args.dry_run):
            print(number)
        return 0

    if args.command == "export":
        write_snapshot(args.db, args.id, args.file)
        return 0

    if args.command == "import":
        print(read_snapshot(args.db, args.file))
        return 0

    if args.command == "capture":
        if len(args.config) > 1:
            raise PolicyError("--config may only be specified once")
        policy = load_policy(
            args.config[0] if args.config else None,
            exclude=args.exclude, exclude_dirs=args.exclude_dir,
        )
        validate_location(args.db, args.root)
        baseline = load_baseline(args.db, args.root, policy) if args.incremental else None
        snapshot = scan(args.root, policy=policy, baseline=baseline)
        print(save_snapshot(args.db, snapshot))
        return 0

    if args.command == "history":
        rows = list_snapshots(args.db)
        header = "id\tcaptured_at\tfiles\tbytes\troot"
        print(header + ("\tpolicy" if args.show_policy else ""))
        for row in rows:
            fields = [
                row.id, row.captured_at, row.file_count, row.total_bytes,
                quote_path(row.root),
            ]
            if args.show_policy:
                fields.append(row.policy.to_json())
            print(*fields, sep="\t")
        return 0

    old, new = load_pair(args.db, args.old, args.new)
    try:
        changes = compare(old, new, allow_policy_mismatch=args.allow_policy_mismatch)
    except PolicyError as exc:
        raise PolicyError(
            f"{exc}. Inspect history --show-policy or use --allow-policy-mismatch"
        ) from exc
    if old.policy != new.policy:
        print("treeledger: warning: scan policies differ. Changes may reflect exclusions.",
              file=sys.stderr)
    report = DiffReport(args.old, args.new, changes)
    print(render(formats[args.format], report))
    return 1 if report.changes else 0


def main(
    argv: Sequence[str] | None = None,
    *,
    reporters: Mapping[str, Reporter] | None = None,
) -> int:
    """Run a command, optionally with trusted, caller-provided diff formats."""
    try:
        formats = available_reporters(reporters)
        parser = _parser(formats)
        try:
            args = parser.parse_args(argv)
        except SystemExit as exit_request:
            # Also return status codes for help and usage errors in embedded calls.
            return exit_request.code
        return _run(args, formats)
    except (LedgerError, OSError, UnicodeError) as exc:
        print(f"treeledger: {single_line(str(exc))}", file=sys.stderr)
        return 2

"""Audit local links and Markdown anchors in documents.

Use :func:`audit_file` for a Markdown file on disk or :func:`audit_markdown`
when the document text is already available.  The module also provides a small
CLI through ``python -m mdlinks`` or direct execution of this file.
"""

from __future__ import annotations

import argparse
from bisect import bisect_right
import fnmatch
import json
import os
from pathlib import Path
from typing import Iterable, NotRequired, Sequence, TypedDict
from urllib.parse import unquote
import re
import sys
import unicodedata


class LinkResult(TypedDict):
    """The result returned for one Markdown link.

    ``reason`` is included when a broken destination has a useful explanation.
    """

    source_file: str
    line_number: int
    link_text: str
    target: str
    status: str
    reason: NotRequired[str]


class AuditSummary(TypedDict):
    """The aggregate returned by :func:`audit_path`."""

    results: list[LinkResult]
    counts: dict[str, int]


_EXTERNAL_SCHEMES = {"http", "https", "mailto", "tel", "ftp"}
_SCHEME_RE = re.compile(r"([A-Za-z][A-Za-z0-9+.-]*):")
_ATX_HEADING_RE = re.compile(r"^[ \t]{0,3}(#{1,6})(?:[ \t]+(.*?)[ \t]*|[ \t]*)$")
_SETEXT_MARKER_RE = re.compile(r"^[ \t]{0,3}(?:=+|-+)[ \t]*$")
_FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
_REFERENCE_DEFINITION_RE = re.compile(r"^[ \t]{0,3}(?:!\s*)?\[([^\]\n]+)\]:[ \t]*(.*?)\s*$")
_WINDOWS_ABSOLUTE_RE = re.compile(r"^[A-Za-z]:[\\/]")
_ESCAPED_PUNCTUATION_RE = re.compile(r"\\([!\"#$%&'()*+,./:;<=>?@\[\\\]^_`{|}~-])")


def _find_closing_bracket(markdown: str, start: int) -> int | None:
    """Return the closing bracket for a link label, if one is present."""

    depth = 0
    escaped = False
    for position in range(start, len(markdown)):
        character = markdown[position]
        if character == "\n":
            return None
        if escaped:
            escaped = False
            continue
        if character == "\\":
            escaped = True
            continue
        if character == "[":
            depth += 1
        elif character == "]":
            if depth == 0:
                return position
            depth -= 1
    return None


def _find_closing_parenthesis(markdown: str, start: int) -> int | None:
    """Return the matching closing parenthesis for a link destination."""

    depth = 1
    escaped = False
    for position in range(start + 1, len(markdown)):
        character = markdown[position]
        if character == "\n":
            return None
        if escaped:
            escaped = False
            continue
        if character == "\\":
            escaped = True
            continue
        if character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth == 0:
                return position
    return None


def _destination(value: str) -> str:
    """Extract a link destination from the contents of ``(...)``.

    Angle-bracket destinations may contain spaces.  For an unbracketed
    destination, whitespace starts an optional Markdown link title, so only
    the first whitespace-delimited part is used.
    """

    value = value.strip()
    if value.startswith("<"):
        closing = value.find(">", 1)
        if closing != -1:
            value = value[1:closing]
        else:
            return value
    else:
        value = value.split(None, 1)[0] if value else ""
    return _ESCAPED_PUNCTUATION_RE.sub(r"\1", value)


def _normalize_reference_label(label: str) -> str:
    """Normalize a reference label for case-insensitive matching."""

    return " ".join(label.strip().casefold().split())


def _reference_definitions(markdown: str) -> tuple[dict[str, str], list[tuple[int, int]]]:
    """Collect reference definitions and their source ranges.

    The first definition for a normalized label wins.  Definition ranges are
    returned so the link scanner does not treat the definition itself as a
    shortcut reference.
    """

    definitions: dict[str, str] = {}
    definition_ranges: list[tuple[int, int]] = []
    offset = 0
    fence_character = ""
    fence_length = 0

    for line in markdown.splitlines(keepends=True):
        line_without_ending = line.rstrip("\r\n")
        fence_match = _FENCE_RE.match(line_without_ending)
        line_end = offset + len(line)
        if fence_character:
            if (
                fence_match
                and fence_match.group(1)[0] == fence_character
                and len(fence_match.group(1)) >= fence_length
            ):
                fence_character = ""
                fence_length = 0
            offset = line_end
            continue
        if fence_match:
            fence_character = fence_match.group(1)[0]
            fence_length = len(fence_match.group(1))
            offset = line_end
            continue

        definition_match = _REFERENCE_DEFINITION_RE.match(line_without_ending)
        if definition_match:
            label = _normalize_reference_label(definition_match.group(1))
            target = _destination(definition_match.group(2))
            if label and label not in definitions:
                definitions[label] = target
            definition_ranges.append((offset, line_end))
        offset = line_end

    return definitions, definition_ranges


def _fenced_code_ranges(markdown: str) -> list[tuple[int, int]]:
    """Return source ranges occupied by fenced code blocks."""

    ranges: list[tuple[int, int]] = []
    offset = 0
    fence_start: int | None = None
    fence_character = ""
    fence_length = 0

    for line in markdown.splitlines(keepends=True):
        line_without_ending = line.rstrip("\r\n")
        fence_match = _FENCE_RE.match(line_without_ending)
        line_end = offset + len(line)
        if fence_start is None:
            if fence_match:
                fence_start = offset
                fence_character = fence_match.group(1)[0]
                fence_length = len(fence_match.group(1))
        elif (
            fence_match
            and fence_match.group(1)[0] == fence_character
            and len(fence_match.group(1)) >= fence_length
        ):
            ranges.append((fence_start, line_end))
            fence_start = None
            fence_character = ""
            fence_length = 0
        offset = line_end

    if fence_start is not None:
        ranges.append((fence_start, len(markdown)))
    return ranges


def _is_escaped(markdown: str, position: int) -> bool:
    """Return whether the character at ``position`` has an odd slash run."""

    slash_count = 0
    position -= 1
    while position >= 0 and markdown[position] == "\\":
        slash_count += 1
        position -= 1
    return bool(slash_count % 2)


def _inline_code_ranges(markdown: str) -> list[tuple[int, int]]:
    """Return ranges occupied by backtick-delimited inline code spans."""

    ranges: list[tuple[int, int]] = []
    position = 0
    while position < len(markdown):
        if markdown[position] != "`" or _is_escaped(markdown, position):
            position += 1
            continue

        run_end = position + 1
        while run_end < len(markdown) and markdown[run_end] == "`":
            run_end += 1
        delimiter = markdown[position:run_end]
        closing = markdown.find(delimiter, run_end)
        if closing == -1:
            ranges.append((position, len(markdown)))
            break
        code_end = closing + len(delimiter)
        ranges.append((position, code_end))
        position = code_end
    return ranges


def _position_in_ranges(position: int, ranges: list[tuple[int, int]]) -> tuple[int, int] | None:
    for start, end in ranges:
        if start <= position < end:
            return start, end
    return None


def _iter_links(
    markdown: str,
    definitions: dict[str, str] | None = None,
    definition_ranges: list[tuple[int, int]] | None = None,
    fenced_ranges: list[tuple[int, int]] | None = None,
    inline_code_ranges: list[tuple[int, int]] | None = None,
):
    """Yield ``(start, is_image, label, destination)`` tuples.

    In addition to inline links, this recognizes full, collapsed, and
    shortcut reference links whose labels are present in ``definitions``.
    """

    if definitions is None or definition_ranges is None:
        definitions, definition_ranges = _reference_definitions(markdown)
    if fenced_ranges is None:
        fenced_ranges = _fenced_code_ranges(markdown)
    if inline_code_ranges is None:
        inline_code_ranges = _inline_code_ranges(markdown)

    position = 0
    while position < len(markdown):
        definition_range = _position_in_ranges(position, definition_ranges)
        if definition_range is not None:
            position = definition_range[1]
            continue
        fenced_range = _position_in_ranges(position, fenced_ranges)
        if fenced_range is not None:
            position = fenced_range[1]
            continue
        inline_code_range = _position_in_ranges(position, inline_code_ranges)
        if inline_code_range is not None:
            position = inline_code_range[1]
            continue

        if _is_escaped(markdown, position):
            position += 1
            continue

        is_image = markdown.startswith("![", position)
        if is_image:
            label_start = position + 2
        elif markdown[position] == "[" and (
            position == 0 or markdown[position - 1] != "!"
        ):
            label_start = position + 1
        else:
            position += 1
            continue

        label_end = _find_closing_bracket(markdown, label_start)
        if label_end is None or label_end + 1 >= len(markdown):
            position += 1
            continue
        label = markdown[label_start:label_end]
        next_position = label_end + 1

        if markdown[next_position : next_position + 1] == "(":
            destination_end = _find_closing_parenthesis(markdown, next_position)
            if destination_end is None:
                position = next_position
                continue
            target = _destination(markdown[next_position + 1 : destination_end])
            yield position, is_image, label, target
            position = destination_end + 1
            continue

        reference_end = label_end
        reference_label = label
        if markdown[next_position : next_position + 1] == "[":
            reference_end = _find_closing_bracket(markdown, next_position + 1)
            if reference_end is None:
                position = next_position
                continue
            explicit_label = markdown[next_position + 1 : reference_end]
            reference_label = explicit_label or label
            next_position = reference_end + 1

        target = definitions.get(_normalize_reference_label(reference_label))
        if target is not None:
            yield position, is_image, label, target
        position = next_position


def _slugify_heading(text: str) -> str:
    """Generate the GitHub-style slug for a heading or anchor fragment."""

    slug: list[str] = []
    pending_space = False
    for character in text.strip().lower():
        if character.isspace():
            pending_space = bool(slug)
            continue

        category = unicodedata.category(character)
        if character == "-" or category[0] in {"L", "M", "N"}:
            if pending_space and slug and slug[-1] != "-":
                slug.append("-")
            slug.append(character)
            pending_space = False

    return "".join(slug).strip("-")


def _heading_slugs(markdown: str) -> set[str]:
    """Return unique GitHub-style slugs for ATX and Setext headings."""

    lines = markdown.splitlines()
    used: set[str] = set()
    next_suffix: dict[str, int] = {}
    fence_character = ""
    fence_length = 0

    def add_heading(title: str) -> None:
        base = _slugify_heading(title)
        if not base:
            return

        suffix = next_suffix.get(base, 0)
        slug = base if suffix == 0 else f"{base}-{suffix}"
        while slug in used:
            suffix += 1
            slug = f"{base}-{suffix}"
        next_suffix[base] = suffix + 1
        used.add(slug)

    for index, line in enumerate(lines):
        fence_match = _FENCE_RE.match(line)
        if fence_character:
            if (
                fence_match
                and fence_match.group(1)[0] == fence_character
                and len(fence_match.group(1)) >= fence_length
            ):
                fence_character = ""
                fence_length = 0
            continue
        if fence_match:
            fence_character = fence_match.group(1)[0]
            fence_length = len(fence_match.group(1))
            continue

        atx_match = _ATX_HEADING_RE.match(line)
        if atx_match:
            title = atx_match.group(2) or ""
            # A closing ATX marker is removed only when separated from text.
            title = re.sub(r"[ \t]+#+[ \t]*$", "", title)
            add_heading(title)
            continue

        if index == 0 or not line.strip() or not _SETEXT_MARKER_RE.match(line):
            continue
        title = lines[index - 1]
        if title.strip() and not _ATX_HEADING_RE.match(title):
            add_heading(title.strip())

    return used


def _same_path(first: Path, second: Path) -> bool:
    """Compare paths while tolerating relative and normalized spellings."""

    try:
        return first.resolve() == second.resolve()
    except (OSError, RuntimeError):
        return first.absolute() == second.absolute()


def _resolve_local_path(target: str, source_file: str) -> Path:
    source_path = Path(source_file)
    path_text = unquote(target.split("#", 1)[0])
    candidate = Path(path_text)
    if _WINDOWS_ABSOLUTE_RE.match(path_text) or path_text.startswith("\\\\"):
        return candidate
    try:
        candidate = candidate.expanduser()
    except (RuntimeError, KeyError):
        pass
    if not candidate.is_absolute():
        candidate = source_path.parent / candidate
    return candidate


def _audit_status(
    target: str,
    source_file: str,
    source_markdown: str,
    source_headings: set[str] | None = None,
    heading_cache: dict[Path, set[str] | None] | None = None,
) -> tuple[str, str | None]:
    """Return a status and optional explanation for a destination."""

    scheme = _SCHEME_RE.match(target)
    if scheme and scheme.group(1).lower() in _EXTERNAL_SCHEMES:
        return "external", None

    has_anchor = "#" in target
    anchor = target.split("#", 1)[1] if has_anchor else ""
    if has_anchor:
        anchor_slug = _slugify_heading(unquote(anchor))
        if not anchor_slug:
            return "broken", "anchor is empty"

        if target.startswith("#"):
            headings = source_headings
            if headings is None:
                headings = _heading_slugs(source_markdown)
        else:
            candidate = _resolve_local_path(target, source_file)
            if not candidate.exists():
                return "broken", "target file does not exist"
            cache_key: Path | None = None
            try:
                if _same_path(candidate, Path(source_file)):
                    target_markdown = source_markdown
                    headings = source_headings
                    if headings is None:
                        headings = _heading_slugs(source_markdown)
                else:
                    cache_key = candidate.resolve()
                    if heading_cache is not None and cache_key in heading_cache:
                        headings = heading_cache[cache_key]
                    else:
                        target_markdown = candidate.read_text(encoding="utf-8")
                        headings = _heading_slugs(target_markdown)
                        if heading_cache is not None:
                            heading_cache[cache_key] = headings
            except (OSError, UnicodeError):
                if heading_cache is not None and cache_key is not None:
                    heading_cache[cache_key] = None
                return "broken", "target document could not be read"

        if headings is None or anchor_slug not in headings:
            return "broken", f"anchor '{unquote(anchor)}' not found"
        return "ok", None

    if not target:
        return "ok", None

    candidate = _resolve_local_path(target, source_file)
    return ("ok", None) if candidate.exists() else ("broken", None)


def audit_markdown(markdown: str, source_file: str | Path = "<string>") -> list[LinkResult]:
    """Audit Markdown text and return one structured result per inline link.

    ``source_file`` identifies the document in returned records and supplies
    the base directory used to resolve relative local destinations.
    """

    source_name = str(source_file)
    definitions, definition_ranges = _reference_definitions(markdown)
    fenced_ranges = _fenced_code_ranges(markdown)
    inline_code_ranges = _inline_code_ranges(markdown)
    line_starts = [0]
    line_starts.extend(
        position + 1 for position, character in enumerate(markdown) if character == "\n"
    )
    source_headings: set[str] | None = None
    heading_cache: dict[Path, set[str] | None] = {}
    results: list[LinkResult] = []
    for start, _is_image, label, target in _iter_links(
        markdown,
        definitions,
        definition_ranges,
        fenced_ranges,
        inline_code_ranges,
    ):
        if "#" in target and source_headings is None:
            source_headings = _heading_slugs(markdown)
        status, reason = _audit_status(
            target,
            source_name,
            markdown,
            source_headings,
            heading_cache,
        )
        result: LinkResult = {
            "source_file": source_name,
            "line_number": bisect_right(line_starts, start),
            "link_text": label,
            "target": target,
            "status": status,
        }
        if reason is not None:
            result["reason"] = reason
        results.append(result)
    return results


def audit_file(path: str | Path) -> list[LinkResult]:
    """Read and audit a UTF-8 Markdown file."""

    markdown_path = Path(path)
    try:
        markdown = markdown_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    return audit_markdown(markdown, source_file=markdown_path)


def _excluded_path(path: Path, root: Path, patterns: Sequence[str]) -> bool:
    """Return whether a path matches one of the user exclusion globs."""

    try:
        relative = path.relative_to(root).as_posix()
    except ValueError:
        relative = path.as_posix()
    candidates = {relative, path.as_posix(), path.name}
    for pattern in patterns:
        normalized_pattern = pattern.replace(os.sep, "/")
        if any(
            candidate == normalized_pattern
            or Path(candidate).match(normalized_pattern)
            or fnmatch.fnmatch(candidate, normalized_pattern)
            for candidate in candidates
        ):
            return True
    return False


def _is_skipped_directory(path: Path) -> bool:
    """Return whether a directory is hidden or a known dependency/git tree."""

    return path.name.startswith(".") or path.name in {"node_modules", ".git"}


def _markdown_files(path: Path, patterns: Sequence[str]) -> Iterable[Path]:
    """Yield Markdown files under ``path`` in deterministic order."""

    if path.is_file():
        if path.suffix.lower() in {".md", ".markdown"} and not _excluded_path(
            path, path.parent, patterns
        ):
            yield path
        return

    if not path.is_dir() or _is_skipped_directory(path):
        return

    for directory, directory_names, file_names in os.walk(path, topdown=True):
        current = Path(directory)
        directory_names[:] = sorted(
            name
            for name in directory_names
            if not _is_skipped_directory(current / name)
            and not _excluded_path(current / name, path, patterns)
        )
        for file_name in sorted(file_names):
            candidate = current / file_name
            if candidate.suffix.lower() not in {".md", ".markdown"}:
                continue
            if _excluded_path(candidate, path, patterns):
                continue
            yield candidate


def audit_path(
    path: str | Path, exclude: str | Sequence[str] | None = None
) -> AuditSummary:
    """Audit one Markdown file or all Markdown files below a directory.

    Hidden directories, ``node_modules``, and ``.git`` are skipped.  ``exclude``
    accepts one glob or a sequence of globs matched against relative paths.
    """

    root = Path(path)
    if exclude is None:
        patterns: tuple[str, ...] = ()
    elif isinstance(exclude, str):
        patterns = (exclude,)
    else:
        patterns = tuple(exclude)

    results: list[LinkResult] = []
    counts = {"ok": 0, "broken": 0, "external": 0}
    for markdown_path in _markdown_files(root, patterns):
        for result in audit_file(markdown_path):
            results.append(result)
            status = result["status"]
            if status in counts:
                counts[status] += 1
    return {"results": results, "counts": counts}


def _count_results(results: Iterable[LinkResult]) -> dict[str, int]:
    """Count link statuses in an iterable of results."""

    counts = {"ok": 0, "broken": 0, "external": 0}
    for result in results:
        status = result["status"]
        if status in counts:
            counts[status] += 1
    return counts


def _format_result(result: LinkResult) -> str:
    """Format one result for the CLI text output."""

    line = (
        f"{result['source_file']}:{result['line_number']} "
        f"[{result['status']}] {result['target']}"
    )
    reason = result.get("reason")
    if reason is None and result["status"] == "broken":
        reason = "target file does not exist"
    if reason:
        line += f" ({reason})"
    return line


def _format_counts(counts: dict[str, int]) -> str:
    """Format status counts for quiet text output."""

    return " ".join(
        f"{status}={counts[status]}" for status in ("ok", "broken", "external")
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mdlinks",
        description="Audit links in Markdown files and directories.",
    )
    parser.add_argument("paths", nargs="+", help="Markdown files or directories to audit")
    parser.add_argument(
        "--json",
        action="store_true",
        dest="json_output",
        help="write results as JSON",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="exclude a matching path, repeat this option as needed",
    )
    parser.add_argument(
        "--only-broken",
        action="store_true",
        help="display only broken links",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="display only the status summary",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command-line interface and return its process exit code."""

    parser = _build_parser()
    try:
        arguments = parser.parse_args(argv)

        input_paths = [Path(value) for value in arguments.paths]
        missing = [str(path) for path in input_paths if not path.exists()]
        if missing:
            parser.error("path does not exist: " + ", ".join(missing))

        all_results: list[LinkResult] = []
        for path in input_paths:
            summary = audit_path(path, exclude=arguments.exclude)
            all_results.extend(summary["results"])
    except (OSError, UnicodeError) as error:
        print(f"mdlinks: {error}", file=sys.stderr)
        return 2
    except SystemExit as error:
        code = error.code
        return code if isinstance(code, int) else 2

    counts = _count_results(all_results)
    displayed_results = (
        [result for result in all_results if result["status"] == "broken"]
        if arguments.only_broken
        else all_results
    )

    if arguments.json_output:
        payload: dict[str, object] = {"counts": counts}
        if not arguments.quiet:
            payload["results"] = displayed_results
        print(json.dumps(payload, ensure_ascii=False))
    elif arguments.quiet:
        print(_format_counts(counts))
    else:
        for result in displayed_results:
            print(_format_result(result))

    return 1 if counts["broken"] else 0


def audit(markdown: str, source_file: str | Path = "<string>") -> list[LinkResult]:
    """Alias for :func:`audit_markdown`."""

    return audit_markdown(markdown, source_file)


__all__ = [
    "AuditSummary",
    "LinkResult",
    "audit",
    "audit_file",
    "audit_markdown",
    "audit_path",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())

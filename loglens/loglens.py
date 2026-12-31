"""Standard-library parsing and analysis helpers for the loglens CLI."""

from __future__ import annotations

from collections import Counter
from datetime import datetime
import argparse
import json
import re
import sys
from typing import Iterable, Iterator, Mapping, Sequence


_LOG_LINE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})"
    r"\s+(?P<level>\S+)\s+(?P<message>.*)$"
)

_LEVEL_PRIORITIES = {
    "DEBUG": 10,
    "INFO": 20,
    "WARNING": 30,
    "ERROR": 40,
    "CRITICAL": 50,
}
_MESSAGE_NUMBER = re.compile(r"\d+")


def _normalized_level(level: object) -> str | None:
    if not isinstance(level, str):
        return None
    return level.upper()


def _normalize_message(message: str) -> str:
    return _MESSAGE_NUMBER.sub("#", message)


def parse_line(line: str) -> dict[str, object]:
    """Parse one supported log line.

    A parsed line has ``time`` as a :class:`datetime`, together with ``level``
    and ``message`` strings.  An unparsable line is represented as
    ``{"raw": line}`` so its original content remains available.
    """

    if not isinstance(line, str):
        raise TypeError("line must be a string")

    # Text files commonly provide the line ending as part of each item.  It is
    # not part of the log record itself, so remove only a trailing line ending.
    content = line.rstrip("\r\n")
    match = _LOG_LINE.fullmatch(content)
    if match is None:
        return {"raw": content}

    try:
        timestamp = datetime.strptime(
            match.group("timestamp").replace("T", " "), "%Y-%m-%d %H:%M:%S"
        )
    except ValueError:
        # A correctly shaped line can still contain an impossible date or time.
        return {"raw": content}

    return {
        "time": timestamp,
        "level": match.group("level"),
        "message": match.group("message"),
    }


def iter_parse_lines(lines: Iterable[str]) -> Iterator[dict[str, object]]:
    """Yield parsed records one line at a time from an iterable of lines."""

    for line in lines:
        yield parse_line(line)


def parse_lines(lines: Iterable[str]) -> list[dict[str, object]]:
    """Parse every line in an iterable and return records in input order."""

    return list(iter_parse_lines(lines))


def count_by_level(records: Iterable[Mapping[str, object]]) -> dict[str, int]:
    """Count structured records by case-insensitive level.

    Raw records do not have a level and are skipped.  Levels that are not in
    the standard set are still counted under their upper-case spelling so no
    structured record is silently discarded.
    """

    counts: dict[str, int] = {}
    for record in records:
        normalized = _normalized_level(record.get("level"))
        if normalized is None:
            continue
        counts[normalized] = counts.get(normalized, 0) + 1
    return counts


def _minimum_level_priority(minimum_level: object) -> int:
    normalized_minimum = _normalized_level(minimum_level)
    if normalized_minimum is None:
        raise ValueError(
            "unknown minimum log level {!r}; expected one of {}".format(
                minimum_level, ", ".join(_LEVEL_PRIORITIES)
            )
        )
    minimum_priority = _LEVEL_PRIORITIES.get(normalized_minimum)
    if minimum_priority is None:
        raise ValueError(
            "unknown minimum log level {!r}; expected one of {}".format(
                minimum_level, ", ".join(_LEVEL_PRIORITIES)
            )
        )
    return minimum_priority


def _iter_filter_levels(
    records: Iterable[Mapping[str, object]], minimum_priority: int
) -> Iterator[Mapping[str, object]]:
    for record in records:
        normalized_level = _normalized_level(record.get("level"))
        if normalized_level is None:
            continue
        priority = _LEVEL_PRIORITIES.get(normalized_level)
        if priority is not None and priority >= minimum_priority:
            yield record


def filter_levels(
    records: Iterable[Mapping[str, object]], minimum_level: str
) -> list[Mapping[str, object]]:
    """Keep records at or above a case-insensitive minimum log level.

    Raw records and records with unknown levels are excluded because they have
    no defined position in the standard severity ordering.  An unknown
    ``minimum_level`` is rejected with a clear :class:`ValueError`.
    """

    return list(_iter_filter_levels(records, _minimum_level_priority(minimum_level)))


def _parse_time_parameter(value: object, parameter_name: str) -> datetime:
    """Convert a range boundary to a datetime with a useful error message."""

    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError(
            f"invalid {parameter_name} time {value!r}; expected a datetime "
            "or ISO 8601 string"
        )

    iso_value = value.strip()
    if iso_value.endswith(("Z", "z")):
        iso_value = iso_value[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(iso_value)
    except ValueError as error:
        raise ValueError(
            f"invalid {parameter_name} time {value!r}; expected a datetime "
            "or ISO 8601 string"
        ) from error


def filter_time_range(
    records: Iterable[Mapping[str, object]],
    start: datetime | str | None = None,
    end: datetime | str | None = None,
) -> list[Mapping[str, object]]:
    """Keep records whose timestamps fall within an inclusive time range.

    Either boundary may be omitted.  Boundaries accept :class:`datetime`
    instances and ISO 8601 strings.  Raw records and records without a
    datetime ``time`` value are skipped.
    """

    start_time = None if start is None else _parse_time_parameter(start, "start")
    end_time = None if end is None else _parse_time_parameter(end, "end")

    if start_time is not None and end_time is not None:
        try:
            reversed_range = start_time > end_time
        except TypeError as error:
            raise ValueError(
                "start and end times must use compatible timezone awareness"
            ) from error
        if reversed_range:
            raise ValueError("start time must be earlier than or equal to end time")

    filtered: list[Mapping[str, object]] = []
    for record in records:
        record_time = record.get("time")
        if not isinstance(record_time, datetime):
            continue
        try:
            if start_time is not None and record_time < start_time:
                continue
            if end_time is not None and record_time > end_time:
                continue
        except TypeError as error:
            raise ValueError(
                "record times and range boundaries must use compatible "
                "timezone awareness"
            ) from error
        filtered.append(record)
    return filtered


def top_messages(
    records: Iterable[Mapping[str, object]], n: int = 10
) -> list[tuple[str, int]]:
    """Return the ``n`` most common normalized messages.

    Every run of digits in a message is replaced with ``#`` before counting,
    so messages such as ``"user 123 failed"`` and ``"user 456 failed"`` share
    one entry.  Raw records and records without a string ``message`` are
    skipped.  Ties retain the order in which the normalized messages first
    appeared.
    """

    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError("top message count n must be a non-negative integer")

    counts: Counter[str] = Counter()
    for record in records:
        message = record.get("message")
        if not isinstance(message, str):
            continue
        normalized = _normalize_message(message)
        counts[normalized] += 1
    return counts.most_common(n)


def _filter_message_patterns(
    records: Iterable[Mapping[str, object]],
    include: str | None = None,
    exclude: str | None = None,
) -> list[Mapping[str, object]]:
    """Apply optional regular-expression filters to record messages."""

    include_pattern, exclude_pattern = _compile_message_patterns(include, exclude)
    return list(_iter_message_patterns(records, include_pattern, exclude_pattern))


def _compile_message_patterns(
    include: str | None, exclude: str | None
) -> tuple[re.Pattern[str] | None, re.Pattern[str] | None]:
    try:
        include_pattern = re.compile(include) if include is not None else None
    except re.error as error:
        raise ValueError(
            f"invalid --grep regular expression {include!r}: {error}"
        ) from error
    try:
        exclude_pattern = re.compile(exclude) if exclude is not None else None
    except re.error as error:
        raise ValueError(
            f"invalid --exclude regular expression {exclude!r}: {error}"
        ) from error
    return include_pattern, exclude_pattern


def _iter_message_patterns(
    records: Iterable[Mapping[str, object]],
    include_pattern: re.Pattern[str] | None,
    exclude_pattern: re.Pattern[str] | None,
) -> Iterator[Mapping[str, object]]:
    for record in records:
        message = record.get("message")
        if include_pattern is not None:
            if not isinstance(message, str) or include_pattern.search(message) is None:
                continue
        if (
            exclude_pattern is not None
            and isinstance(message, str)
            and exclude_pattern.search(message) is not None
        ):
            continue
        yield record


def _iter_filtered_records(
    records: Iterable[Mapping[str, object]],
    minimum_priority: int | None,
    include_pattern: re.Pattern[str] | None,
    exclude_pattern: re.Pattern[str] | None,
) -> Iterator[Mapping[str, object]]:
    filtered: Iterable[Mapping[str, object]] = records
    if minimum_priority is not None:
        filtered = _iter_filter_levels(filtered, minimum_priority)
    if include_pattern is not None or exclude_pattern is not None:
        filtered = _iter_message_patterns(filtered, include_pattern, exclude_pattern)
    yield from filtered


def _summarize_records(
    records: Iterable[Mapping[str, object]], top_n: int | None
) -> tuple[int, dict[str, int], list[tuple[str, int]] | None]:
    total = 0
    level_counts: dict[str, int] = {}
    message_counts: Counter[str] | None = Counter() if top_n is not None else None

    for record in records:
        total += 1
        normalized_level = _normalized_level(record.get("level"))
        if normalized_level is not None:
            level_counts[normalized_level] = level_counts.get(normalized_level, 0) + 1
        if message_counts is not None:
            message = record.get("message")
            if isinstance(message, str):
                message_counts[_normalize_message(message)] += 1

    top_results = None if message_counts is None else message_counts.most_common(top_n)
    return total, level_counts, top_results


def _build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="loglens",
        description="Analyze plain-text log files.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    stats_parser = subparsers.add_parser(
        "stats", help="print the total record count and counts by level"
    )
    stats_parser.add_argument(
        "path",
        nargs="?",
        default="-",
        metavar="PATH",
        help="log file path, or '-' for stdin (default: stdin)",
    )
    stats_parser.add_argument(
        "--json",
        action="store_true",
        help="output statistics as JSON",
    )
    stats_parser.add_argument(
        "--level",
        metavar="LEVEL",
        help="include only records at or above LEVEL",
    )
    stats_parser.add_argument(
        "--top",
        type=_positive_integer,
        metavar="N",
        help="include the N most common normalized messages",
    )
    stats_parser.add_argument(
        "--grep",
        metavar="PATTERN",
        help="include records whose message matches PATTERN",
    )
    stats_parser.add_argument(
        "--exclude",
        metavar="PATTERN",
        help="exclude records whose message matches PATTERN",
    )
    return parser


def _positive_integer(value: str) -> int:
    try:
        integer = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be a positive integer") from error
    if integer <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return integer


def main(argv: Sequence[str] | None = None) -> int:
    """Run the loglens command-line interface and return its exit status."""

    parser = _build_argument_parser()
    args = parser.parse_args(argv)

    try:
        minimum_priority = (
            None
            if args.level is None
            else _minimum_level_priority(args.level)
        )
        include_pattern, exclude_pattern = _compile_message_patterns(
            args.grep, args.exclude
        )
    except ValueError as error:
        parser.error(str(error))

    def summarize_stream(
        stream: Iterable[str],
    ) -> tuple[int, dict[str, int], list[tuple[str, int]] | None]:
        records = _iter_filtered_records(
            iter_parse_lines(stream),
            minimum_priority,
            include_pattern,
            exclude_pattern,
        )
        return _summarize_records(records, args.top)

    try:
        if args.path == "-":
            total, level_counts, top_results = summarize_stream(sys.stdin)
        else:
            with open(args.path, "r", encoding="utf-8") as stream:
                total, level_counts, top_results = summarize_stream(stream)
    except OSError as error:
        parser.error(f"cannot read {args.path!r}: {error}")

    result: dict[str, object] = {
        "total": total,
        "levels": level_counts,
    }
    if top_results is not None:
        result["top_messages"] = [
            {"message": message, "count": count}
            for message, count in top_results
        ]

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        return 0

    print(f"Total: {result['total']}")
    for level, count in level_counts.items():
        print(f"{level}: {count}")
    if top_results is not None:
        print("Top messages:")
        for message, count in top_results:
            print(f"{message}: {count}")
    return 0


__all__ = [
    "parse_line",
    "iter_parse_lines",
    "parse_lines",
    "count_by_level",
    "filter_levels",
    "filter_time_range",
    "top_messages",
    "main",
]


if __name__ == "__main__":
    raise SystemExit(main())

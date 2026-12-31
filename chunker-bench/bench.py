"""Synthetic performance workloads for the asynchronous Markdown chunker."""

import asyncio
import argparse
import json
from dataclasses import dataclass
from statistics import mean, median
from time import perf_counter

from chunking.markdown import MarkdownChunker


@dataclass(frozen=True)
class Workload:
    name: str
    markdown: str
    chunk_size: int
    chunk_overlap: int


@dataclass(frozen=True)
class Result:
    workload: Workload
    elapsed_ms: float
    chunks: list[str]


def build_large_table(row_count: int = 5000) -> str:
    """Build a table with exactly ``row_count`` data rows."""
    header = "| ID | Name | Status | Details |"
    separator = "| --- | --- | --- | --- |"
    rows = [
        f"| {row_id} | item-{row_id:05d} | "
        f"{'ok' if row_id % 7 else 'review'} | generated benchmark row {row_id} |"
        for row_id in range(1, row_count + 1)
    ]
    return "\n".join((header, separator, *rows)) + "\n"


def build_mixed_document(section_count: int = 12) -> str:
    """Build headings, prose, tables, and prose after each table."""
    parts = [
        "# Mixed synthetic document",
        "",
        "This fixture combines sections, prose, and tables for a representative workload.",
        "",
    ]
    for section in range(1, section_count + 1):
        parts.extend(
            [
                f"## Section {section}",
                "",
                (
                    f"Section {section} introduces a paragraph with several sentences. "
                    "The text gives the recursive splitter meaningful prose boundaries "
                    "before and after the table below."
                ),
                "",
                "| Key | Value | Note |",
                "| --- | --- | --- |",
            ]
        )
        parts.extend(
            f"| {section}-{row} | value-{row:02d} | section {section} row {row} |"
            for row in range(1, 9)
        )
        parts.extend(
            [
                "",
                (
                    "After the table, this paragraph checks the mixed workload's "
                    "continuation handling and heading context."
                ),
                "",
            ]
        )
    return "\n".join(parts)


def build_pipe_heavy_document(line_count: int = 750) -> str:
    """Build non-table lines containing many literal and escaped pipes."""
    parts = ["# Pipe-heavy lines", ""]
    for line_number in range(1, line_count + 1):
        fields = " | ".join(
            f"field{field_number}={line_number * field_number}"
            for field_number in range(1, 15)
        )
        parts.append(f"record-{line_number:04d}: {fields} \\| literal-pipe")
    return "\n".join(parts) + "\n"


def make_workloads(
    row_count: int = 5000, chunk_size_override: int | None = None
) -> tuple[Workload, ...]:
    def configured_size(default_size: int) -> int:
        return chunk_size_override or default_size

    def configured_overlap(default_overlap: int) -> int:
        if chunk_size_override is None:
            return default_overlap
        # Keep an approximately ten percent overlap for custom small sizes.
        return min(default_overlap, chunk_size_override // 10)

    return (
        Workload(
            f"large-table-{row_count}",
            build_large_table(row_count),
            chunk_size=configured_size(1000),
            chunk_overlap=configured_overlap(100),
        ),
        Workload(
            "mixed-markdown",
            build_mixed_document(),
            chunk_size=configured_size(800),
            chunk_overlap=configured_overlap(80),
        ),
        Workload(
            "pipe-heavy-lines",
            build_pipe_heavy_document(),
            chunk_size=configured_size(800),
            chunk_overlap=configured_overlap(80),
        ),
    )


async def measure(workload: Workload, repeat: int = 1) -> Result:
    chunker = MarkdownChunker(
        chunk_size=workload.chunk_size,
        chunk_overlap=workload.chunk_overlap,
    )
    timings = []
    chunks: list[str] = []
    for _ in range(repeat):
        started = perf_counter()
        chunks = await chunker.chunk(workload.markdown)
        timings.append((perf_counter() - started) * 1000)
    return Result(workload, median(timings), chunks)


def positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rows",
        type=positive_int,
        default=5000,
        metavar="N",
        help="number of data rows in the large-table workload (default: 5000)",
    )
    parser.add_argument(
        "--chunk-size",
        type=positive_int,
        default=None,
        metavar="N",
        help="override chunk size for every workload",
    )
    parser.add_argument(
        "--repeat",
        type=positive_int,
        default=1,
        metavar="N",
        help="repeat each workload N times and report median time (default: 1)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit benchmark metadata and results as JSON",
    )
    return parser.parse_args(argv)


def result_as_dict(result: Result) -> dict[str, object]:
    sizes = [len(chunk) for chunk in result.chunks]
    return {
        "workload": result.workload.name,
        "source_chars": len(result.workload.markdown),
        "chunk_size": result.workload.chunk_size,
        "chunk_overlap": result.workload.chunk_overlap,
        "time_ms": round(result.elapsed_ms, 2),
        "chunks": len(sizes),
        "min_chunk_chars": min(sizes),
        "avg_chunk_chars": round(mean(sizes), 1),
        "max_chunk_chars": max(sizes),
        "output_chars": sum(sizes),
    }


async def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    results = [
        await measure(workload, args.repeat)
        for workload in make_workloads(args.rows, args.chunk_size)
    ]

    if args.json:
        print(
            json.dumps(
                {
                    "repeat": args.repeat,
                    "statistic": "median",
                    "rows": args.rows,
                    "chunk_size_override": args.chunk_size,
                    "results": [result_as_dict(result) for result in results],
                },
                indent=2,
            )
        )
        return

    print(f"MarkdownChunker benchmark (median of {args.repeat} run(s))")
    settings = [f"rows={args.rows}", f"repeat={args.repeat}"]
    if args.chunk_size is not None:
        settings.append(f"chunk_size={args.chunk_size}")
    print(", ".join(settings))
    print(
        f"{'workload':<20} {'source':>10} {'time ms':>10} "
        f"{'chunks':>8} {'min':>8} {'avg':>8} {'max':>8} {'output':>10}"
    )
    for result in results:
        stats = result_as_dict(result)
        print(
            f"{result.workload.name:<20} "
            f"{stats['source_chars']:>10} "
            f"{stats['time_ms']:>10.2f} "
            f"{stats['chunks']:>8} "
            f"{stats['min_chunk_chars']:>8} "
            f"{stats['avg_chunk_chars']:>8.1f} "
            f"{stats['max_chunk_chars']:>8} "
            f"{stats['output_chars']:>10}"
        )


if __name__ == "__main__":
    asyncio.run(main())

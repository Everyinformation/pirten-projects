# Chunker boundary tests and benchmarks

This repository is an independent boundary-test and benchmark toolkit for the
Markdown chunker in `chunking/markdown.py`. The goal is to make the chunker's
behavior observable at the edges where regressions are easiest to introduce,
then provide repeatable measurements for future changes without coupling the
checks to an application that uses the chunker in production.

## What is being exercised

- Markdown sections and heading context
- Tables, including repeated headers and row-preserving splits
- Recursive splitting of prose that exceeds the target size
- Chunk-size and overlap validation
- Empty input and unheaded documents
- Table boundaries at headings, blockquotes, lists, and end of file
- Long table rows, large headers, CRLF input, and Unicode/CJK content
- Fenced code and raw HTML containing pipe characters
- Tables interleaved with fenced code, including fenced pseudo-tables and
  complete fenced content after a table

`MarkdownChunker` is asynchronous. Its main API is
`await MarkdownChunker(...).chunk(markdown_text, **overrides)`, which returns a
`list[str]`. The constructor accepts `chunk_size`, `chunk_overlap`,
`include_heading_context`, `max_heading_depth`, `min_chunk_size`, and
`continuation_prefix`. A call to `chunk` can override `chunk_size` and
`chunk_overlap` for that invocation.

## Smoke check

The small end-to-end check in `smoke.py` runs the async API against a document
with a heading, prose, and a Markdown table. Run it from the repository root
with:

```bash
python3 smoke.py
```

It prints each returned chunk and its character count. The table output makes
the chunker's row-preserving behavior visible, including the repeated table
header when the table spans chunks.

## Benchmark

`bench.py` generates a 5,000-row table, a mixed headings/prose/tables document,
and a pipe-heavy document. By default it times each workload once and reports
the median elapsed time, chunk count, minimum, average, and maximum chunk sizes,
plus the total output size. Use `--repeat N` to repeat each workload N times and
report the median of those timings.

```bash
python3 bench.py
```

The CLI accepts `--rows N` to change the large-table row count and
`--chunk-size N` to use one target size for every workload. Add `--json` for a
machine-readable object containing the repeat count, median statistic, requested
settings, and the same per-workload statistics.

`--repeat` must be a positive integer. Values such as `0`, negative numbers,
and non-integers are rejected before any workload is generated.

```bash
python3 bench.py --rows 1000 --chunk-size 512 --repeat 3 --json
```

The default is `--repeat 1`. The final repeat-mode check uses:

```bash
python3 bench.py --repeat 3 --json
```

## Tests

Run the boundary suite with:

```bash
python3 -m unittest discover -v
```

The suite currently contains 21 tests across `test_boundary.py` and
`test_bench.py`. They cover table boundaries, heading context, protected
Markdown blocks, input edge cases, fenced-code/table interleaving, and CLI
validation. The final run passed all 21 tests.

The latest `--repeat 3` benchmark run used the median timing built into
`bench.py`:

| Workload | Source chars | Median ms | Chunks | Min | Avg | Max | Output chars |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| large-table-5000 | 290,701 | 41.02 | 313 | 174 | 986.6 | 998 | 308,796 |
| mixed-markdown | 7,555 | 0.58 | 13 | 107 | 602.2 | 657 | 7,829 |
| pipe-heavy-lines | 167,724 | 19.10 | 250 | 602 | 749.6 | 763 | 187,391 |

Timing varies by machine and process load.

## Direction for the toolkit

Boundary tests should assert stable, user-visible properties rather than
reimplementing the chunker's internals. Benchmarks should report throughput,
chunk counts, sizes, and representative Markdown fixtures so that correctness
and performance can be reviewed together. The toolkit is intentionally kept
separate from the chunker implementation so it can catch behavior changes
across refactors.

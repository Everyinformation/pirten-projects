"""Boundary tests for Markdown table chunking."""

import asyncio
import unittest

from chunking.markdown import MarkdownChunker


TABLE_HEADER = "| ID | Description |"
TABLE_SEPARATOR = "| --- | --- |"
TABLE_ROWS = (
    "| 1 | alpha |",
    "| 2 | beta |",
    "| 3 | gamma |",
    "| 4 | delta |",
)
TABLE_DOCUMENT = "\n".join((TABLE_HEADER, TABLE_SEPARATOR, *TABLE_ROWS)) + "\n"


class MarkdownTableBoundaryTests(unittest.TestCase):
    def _chunk_table(self) -> list[str]:
        return asyncio.run(
            MarkdownChunker(
                chunk_size=40,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(TABLE_DOCUMENT)
        )

    def test_table_split_repeats_header_and_separator(self) -> None:
        chunks = self._chunk_table()

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        self.assertIn(TABLE_HEADER, chunks[0])
        self.assertIn(TABLE_SEPARATOR, chunks[0])
        for continuation in chunks[1:]:
            self.assertIn(TABLE_HEADER, continuation)
            self.assertIn(TABLE_SEPARATOR, continuation)

    def test_table_data_rows_are_never_cut_in_half(self) -> None:
        chunks = self._chunk_table()

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        complete_table_lines = {TABLE_HEADER, TABLE_SEPARATOR, *TABLE_ROWS}
        for chunk in chunks:
            for line in chunk.splitlines():
                if line.startswith("|"):
                    self.assertIn(line, complete_table_lines)

        for row in TABLE_ROWS:
            containing_chunks = [chunk for chunk in chunks if row in chunk]
            self.assertEqual(
                len(containing_chunks),
                1,
                f"data row should occur intact in exactly one chunk: {row}",
            )

    def test_oversized_data_row_is_kept_whole_in_own_chunk(self) -> None:
        chunk_size = 40
        oversized_row = "| 1 | " + ("x" * 80) + " |"
        short_row = "| 2 | ok |"
        document = "\n".join(
            (TABLE_HEADER, TABLE_SEPARATOR, oversized_row, short_row)
        ) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=chunk_size,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(oversized_row), chunk_size)
        self.assertGreater(len(chunks), 1, "fixture must produce a separate row chunk")
        oversized_chunks = [chunk for chunk in chunks if oversized_row in chunk]
        self.assertEqual(len(oversized_chunks), 1)
        oversized_chunk = oversized_chunks[0]
        self.assertGreater(len(oversized_chunk), chunk_size)
        self.assertNotIn(short_row, oversized_chunk)
        self.assertEqual(sum(short_row in chunk for chunk in chunks), 1)

    def test_large_header_repeats_with_bounded_output(self) -> None:
        chunk_size = 80
        column_count = 12
        header = "| " + " | ".join(
            f"Column {index:02d} " + ("H" * 14)
            for index in range(1, column_count + 1)
        ) + " |"
        separator = "| " + " | ".join("---" for _ in range(column_count)) + " |"
        rows = tuple(
            "| " + " | ".join(
                str(row_number) if column == 0 else "x"
                for column in range(column_count)
            ) + " |"
            for row_number in range(1, 11)
        )
        document = "\n".join((header, separator, *rows)) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=chunk_size,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(header), chunk_size)
        self.assertLess(max(map(len, rows)), chunk_size)
        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        for chunk in chunks:
            self.assertIn(header, chunk)
            self.assertIn(separator, chunk)

        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)

        self.assertLessEqual(len(chunks), len(rows))
        repeated_prefix_size = len(header) + len(separator) + 2
        total_output_size = sum(map(len, chunks))
        self.assertLessEqual(
            total_output_size,
            len(document) + (len(chunks) - 1) * repeated_prefix_size,
        )

    def test_blockquote_table_rows_are_preserved_verbatim(self) -> None:
        header = "> | ID | Description |"
        separator = "> | --- | --- |"
        rows = (
            "> | 1 | alpha |",
            "> | 2 | beta |",
            "> | 3 | gamma |",
        )
        document = "\n".join((header, separator, *rows)) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        for chunk in chunks:
            self.assertIn(header, chunk)
            self.assertIn(separator, chunk)
        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)

    def test_list_table_rows_are_preserved_verbatim(self) -> None:
        header = "- | ID | Description |"
        separator = "  | --- | --- |"
        rows = (
            "  | 1 | alpha |",
            "  | 2 | beta |",
            "  | 3 | gamma |",
            "  | 4 | delta |",
        )
        document = "\n".join((header, separator, *rows)) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)

    def test_fenced_code_with_pipes_is_not_treated_as_table(self) -> None:
        header = "| Name | Value |"
        separator = "| --- | --- |"
        rows = (
            "| alpha | one |",
            "| beta | two |",
            "| gamma | three |",
        )
        document = "\n".join(("```text", header, separator, *rows, "```")) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        combined = "".join(chunks)
        self.assertEqual(combined, document)
        self.assertEqual(combined.count(header), 1)
        self.assertEqual(combined.count(separator), 1)
        for row in rows:
            self.assertEqual(combined.count(row), 1)

    def test_fenced_pseudo_table_before_real_table_is_not_detected(self) -> None:
        fake_header = "| fake | table |"
        fake_separator = "| ----- | ----- |"
        fake_row = "| inside | fence |"
        real_header = "| ID | Value |"
        real_separator = "| --- | --- |"
        real_rows = ("| 1 | alpha |", "| 2 | beta |")
        document = "\n".join(
            (
                "```markdown",
                fake_header,
                fake_separator,
                fake_row,
                "```",
                real_header,
                real_separator,
                *real_rows,
            )
        ) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=40,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        fence_text = "\n".join(
            ("```markdown", fake_header, fake_separator, fake_row, "```")
        )
        self.assertEqual("".join(chunks[:2]), fence_text)
        self.assertEqual(sum(fake_header in chunk for chunk in chunks), 1)
        self.assertEqual(sum(fake_separator in chunk for chunk in chunks), 1)
        self.assertEqual(sum(fake_row in chunk for chunk in chunks), 1)

        real_chunks = chunks[2:]
        self.assertEqual(len(real_chunks), 2)
        for chunk in real_chunks:
            self.assertIn(real_header, chunk)
            self.assertIn(real_separator, chunk)
        for row in real_rows:
            self.assertEqual(sum(row in chunk for chunk in real_chunks), 1)

    def test_table_followed_by_fence_preserves_fenced_content(self) -> None:
        header = "| ID | Value |"
        separator = "| --- | --- |"
        rows = ("| 1 | alpha |", "| 2 | beta |")
        table_text = "\n".join((header, separator, *rows))
        fence_text = "\n".join(
            (
                "```python",
                'rows = ["| fake | row |", "| --- | --- |"]',
                'print("| inside | fence |")',
                "```",
            )
        ) + "\n"
        document = table_text + "\n" + fence_text

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=100,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertEqual(chunks, [table_text, fence_text])

    def test_raw_html_with_pipes_is_not_treated_as_table(self) -> None:
        header = "| Name | Value |"
        separator = "| --- | --- |"
        rows = (
            "| alpha | one |",
            "| beta | two |",
            "| gamma | three |",
        )
        document = "\n".join(("<div>", header, separator, *rows, "</div>")) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        combined = "".join(chunks)
        self.assertEqual(combined, document)
        self.assertEqual(combined.count(header), 1)
        self.assertEqual(combined.count(separator), 1)
        for row in rows:
            self.assertEqual(combined.count(row), 1)

    def test_heading_context_is_carried_on_section_continuations(self) -> None:
        document = """# Guide

## Details

### More

This section has enough prose to force several chunks while retaining its
heading context on every continuation. Another sentence adds more detail for
the boundary test.
"""
        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 2, "fixture must produce continuations")
        context = "... Guide > Details\n\n"
        self.assertEqual(chunks[0], "# Guide\n\n## Details\n\n### More")
        for continuation in chunks[1:]:
            self.assertTrue(
                continuation.startswith(context),
                f"missing heading context in chunk: {continuation!r}",
            )

    def test_prose_after_table_keeps_section_heading_context(self) -> None:
        document = """# Guide

## Data

| ID | Value |
| --- | --- |
| 1 | alpha |
| 2 | beta |
| 3 | gamma |

After the table, this prose explains what the values mean and keeps the
section heading context for the next chunk.
"""
        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=80,
                chunk_overlap=0,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 2, "fixture must include table and prose chunks")
        prose_chunks = [chunk for chunk in chunks if "After the table" in chunk]
        self.assertEqual(len(prose_chunks), 1)
        self.assertTrue(
            prose_chunks[0].startswith("... Guide > Data\n\n"),
            f"missing table section context: {prose_chunks[0]!r}",
        )

    def test_empty_input_returns_no_chunks(self) -> None:
        chunks = asyncio.run(MarkdownChunker().chunk(""))

        self.assertEqual(chunks, [])

    def test_whitespace_only_input_returns_no_chunks(self) -> None:
        chunks = asyncio.run(MarkdownChunker().chunk(" \t\r\n  \n"))

        self.assertEqual(chunks, [])

    def test_crlf_table_rows_are_chunked_without_loss(self) -> None:
        header = "| ID | Value |"
        separator = "| --- | --- |"
        rows = (
            "| 1 | alpha |",
            "| 2 | beta |",
            "| 3 | gamma |",
        )
        document = "\r\n".join((header, separator, *rows)) + "\r\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=40,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        for chunk in chunks:
            self.assertIn(header, chunk)
            self.assertIn(separator, chunk)
        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)

    def test_unicode_and_cjk_content_round_trips(self) -> None:
        document = "这是一个中文段落，用于测试分块。第二句包含日本語、한국어和🚀。"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=12,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        self.assertEqual("".join(chunks), document)
        for token in ("中文", "日本語", "한국어", "🚀"):
            self.assertIn(token, "".join(chunks))

    def test_table_at_eof_without_newline_preserves_last_row(self) -> None:
        header = "| ID | Value |"
        separator = "| --- | --- |"
        rows = (
            "| 1 | alpha |",
            "| 2 | beta |",
            "| 3 | gamma |",
        )
        document = "\n".join((header, separator, *rows))

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=40,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertFalse(document.endswith("\n"))
        self.assertGreater(len(chunks), 1, "fixture must split across chunks")
        for chunk in chunks:
            self.assertIn(header, chunk)
            self.assertIn(separator, chunk)
        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)
        self.assertTrue(chunks[-1].endswith(rows[-1]))
        self.assertFalse(chunks[-1].endswith("\n"))

    def test_table_immediately_after_heading_preserves_boundary(self) -> None:
        header = "| ID | Value |"
        separator = "| --- | --- |"
        rows = (
            "| 1 | alpha |",
            "| 2 | beta |",
            "| 3 | gamma |",
        )
        document = "\n".join(("# Data", header, separator, *rows)) + "\n"

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=60,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertGreater(len(chunks), 1, "fixture must split the adjacent table")
        self.assertTrue(chunks[0].startswith(f"# Data\n{header}\n{separator}"))
        for chunk in chunks:
            self.assertIn(header, chunk)
            self.assertIn(separator, chunk)
        for row in rows:
            self.assertEqual(sum(row in chunk for chunk in chunks), 1)

    def test_table_immediately_followed_by_blockquote_stays_chunk_complete(self) -> None:
        header = "| ID | Value |"
        separator = "| --- | --- |"
        rows = (
            "| 1 | alpha |",
            "| 2 | beta |",
            "| 3 | gamma |",
        )
        quote = "> The table is followed by this quote.\n> Its two lines stay together.\n"
        document = "\n".join((header, separator, *rows)) + "\n" + quote

        chunks = asyncio.run(
            MarkdownChunker(
                chunk_size=80,
                chunk_overlap=0,
                include_heading_context=False,
            ).chunk(document)
        )

        self.assertEqual(len(chunks), 2)
        table_chunk, quote_chunk = chunks
        self.assertTrue(table_chunk.endswith(rows[-1]))
        for line in (header, separator, *rows):
            self.assertIn(line, table_chunk)
        self.assertNotIn("> ", table_chunk)
        self.assertEqual(quote_chunk, quote)


if __name__ == "__main__":
    unittest.main()

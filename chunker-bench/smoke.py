"""Small end-to-end smoke check for the asynchronous Markdown chunker."""

import asyncio

from chunking.markdown import MarkdownChunker


DOCUMENT = """# Release Notes

A compact smoke document.

## Changes

| Change | Owner |
| --- | --- |
| Added chunks | Team A |
| Fixed tables | Team B |
| Shipped smoke test | Team C |
"""


async def main() -> None:
    chunker = MarkdownChunker(chunk_size=120, chunk_overlap=8)
    chunks = await chunker.chunk(DOCUMENT)

    print(f"chunks: {len(chunks)}")
    for index, chunk in enumerate(chunks, start=1):
        print(f"\n--- chunk {index} ({len(chunk)} chars) ---")
        print(chunk)


if __name__ == "__main__":
    asyncio.run(main())

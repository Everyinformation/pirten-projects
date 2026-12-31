"""Dispatch positional and keyword arguments to multiple callbacks."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


async def main() -> None:
    signal = Signal("more-example")

    async def record(label: str, *, count: int) -> None:
        print(f"{label}: count={count}")

    async def summarize(label: str, *, count: int) -> None:
        print(f"summary: {label.upper()} x{count}")

    signal.append(record)
    signal.append(summarize)
    signal.freeze()
    await signal.send("item", count=2)


if __name__ == "__main__":
    asyncio.run(main())

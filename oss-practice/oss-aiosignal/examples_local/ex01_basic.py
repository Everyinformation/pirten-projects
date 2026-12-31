"""The most basic aiosignal example."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


async def main() -> None:
    signal = Signal("basic-example")

    @signal
    async def greet(name: str) -> None:
        print(f"greeted {name}")

    signal.freeze()
    print(f"frozen: {signal.frozen}")
    await signal.send("Ada")


if __name__ == "__main__":
    asyncio.run(main())

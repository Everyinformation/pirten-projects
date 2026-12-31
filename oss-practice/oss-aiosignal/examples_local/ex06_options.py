"""Show Signal's owner argument and typed positional parameters."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


class Worker:
    def __repr__(self) -> str:
        return "<Worker>"


async def main() -> None:
    owner = Worker()
    signal = Signal[str, int](owner)
    print(f"initial: {signal!r}")

    async def report(label: str, count: int) -> None:
        print(f"received: {label} x{count}")

    signal.append(report)
    signal.freeze()
    print(f"frozen: {signal.frozen}")
    await signal.send("deploy", 2)


if __name__ == "__main__":
    asyncio.run(main())

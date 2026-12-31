"""A few edge cases for aiosignal.Signal."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


async def main() -> None:
    signal = Signal("edge-example")

    try:
        await signal.send()
    except RuntimeError as exc:
        print(f"before freeze: {type(exc).__name__}: {exc}")

    signal.freeze()
    await signal.send()
    print("empty frozen signal: completed")

    checked = Signal("checked-input")

    async def report(value: str) -> None:
        if not value:
            raise ValueError("value cannot be empty")
        print(f"received: {value!r}")

    checked.append(report)
    checked.freeze()
    await checked.send("雪 ☃ <&>")

    try:
        await checked.send("")
    except ValueError as exc:
        print(f"empty input: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())

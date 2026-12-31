"""Pass Unicode event data through an aiosignal.Signal."""

import asyncio
import sys
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


class ChineseComponent:
    def __repr__(self) -> str:
        return "<中文组件>"


async def main() -> None:
    signal = Signal(ChineseComponent())

    @signal
    async def record(event: str, *, message: str) -> None:
        print(f"收到事件: {event}")
        print(f"消息内容: {message}")

    signal.freeze()
    await signal.send("用户.已登录", message="你好，世界 🌏")


if __name__ == "__main__":
    asyncio.run(main())

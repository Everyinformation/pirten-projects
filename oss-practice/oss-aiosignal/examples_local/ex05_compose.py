"""Compose aiosignal with dataclasses and asyncio.Queue."""

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path

# Make sure this example imports the checkout's local aiosignal package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from aiosignal import Signal


@dataclass(frozen=True)
class Message:
    topic: str
    body: str


class MessageBus:
    def __init__(self) -> None:
        self.messages: asyncio.Queue[Message] = asyncio.Queue()
        self.published = Signal(self)


async def main() -> None:
    bus = MessageBus()

    @bus.published
    async def enqueue(message: Message) -> None:
        await bus.messages.put(message)
        print(f"queued: {message.topic}")

    @bus.published
    async def audit(message: Message) -> None:
        print(f"audit: {message.topic} ({len(message.body)} chars)")

    bus.published.freeze()

    message = Message("build.finished", "package ready")
    await bus.published.send(message)
    received = await bus.messages.get()
    print(f"consumed: {received.topic} -> {received.body}")
    bus.messages.task_done()
    await bus.messages.join()


if __name__ == "__main__":
    asyncio.run(main())

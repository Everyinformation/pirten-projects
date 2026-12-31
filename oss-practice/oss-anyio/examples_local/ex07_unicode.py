from __future__ import annotations

import sys
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio
from anyio.streams.text import TextReceiveStream


async def main() -> None:
    message = "你好，AnyIO！🌏"
    data = message.encode("utf-8")
    # 在“你”的第 2 个字节后、🌏 的最后 2 个字节前切分。
    chunks = (data[:2], data[2:-2], data[-2:])
    sender, receiver = anyio.create_memory_object_stream[bytes](len(chunks))

    async with TextReceiveStream(receiver, encoding="utf-8") as stream:
        async with sender:
            for chunk in chunks:
                await sender.send(chunk)

        parts = [part async for part in stream]

    restored = "".join(parts)
    print("各块字节数", [len(chunk) for chunk in chunks])
    print("解码片段", parts)
    print("还原文本", restored)
    assert restored == message


if __name__ == "__main__":
    anyio.run(main)

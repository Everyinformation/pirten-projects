from __future__ import annotations

import sys
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio


async def square(number: int) -> int:
    await anyio.sleep(0)
    return number * number


async def main() -> None:
    async with anyio.create_task_group() as tg:
        first = tg.start_soon(square, 3, name="3 的平方")
        second = tg.start_soon(square, 4, name="4 的平方")

    # 任务组正常退出后，按指定顺序读取两个任务的结果。
    for handle in (first, second):
        print(f"{handle.name} = {handle.return_value}")


if __name__ == "__main__":
    anyio.run(main)

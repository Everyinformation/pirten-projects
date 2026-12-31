from __future__ import annotations

import sys
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio


async def count_items(
    confirmed: anyio.Event, *, task_status: anyio.abc.TaskStatus[int]
) -> int:
    items_per_box = (12, 8, 15)
    task_status.started(len(items_per_box))
    await confirmed.wait()
    return sum(items_per_box)


async def main() -> None:
    confirmed = anyio.Event()
    async with anyio.create_task_group() as tg:
        handle = await tg.start(
            count_items, confirmed, name="库存盘点", return_handle=True
        )
        print(f"{handle.name}已就绪，共 {handle.start_value} 箱")

        # 先查看启动值，再通知子任务继续并等待最终结果。
        confirmed.set()
        total = await handle
        print(f"盘点完成，共 {total} 件")


if __name__ == "__main__":
    anyio.run(main)

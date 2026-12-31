"""在同步脚本或 asyncio 任务中汇总多批模拟入库记录。"""

import asyncio
import csv
import sys
from collections import Counter
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入本仓库中的 sniffio。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sniffio


BATCHES = (
    "商品,数量\n铅笔,12\n橡皮,5\n",
    "商品,数量\n铅笔,8\n橡皮,3\n",
)


def add_batch(totals, batch):
    for row in csv.DictReader(StringIO(batch)):
        totals[row["商品"]] += int(row["数量"])


async def count_async(batches):
    totals = Counter()
    for batch in batches:
        add_batch(totals, batch)
        # 每处理完一批，就让其他就绪的任务有机会运行。
        await asyncio.sleep(0)
    return dict(totals)


def stock_report(batches):
    """同步调用直接返回汇总结果，在 asyncio 任务中需 await。"""
    try:
        library = sniffio.current_async_library()
    except sniffio.AsyncLibraryNotFoundError:
        totals = Counter()
        for batch in batches:
            add_batch(totals, batch)
        return dict(totals)

    if library == "asyncio":
        return count_async(batches)
    raise RuntimeError(f"暂不支持的异步库：{library}")


async def async_report():
    return await stock_report(BATCHES)


if __name__ == "__main__":
    sync_totals = stock_report(BATCHES)
    async_totals = asyncio.run(async_report())
    assert sync_totals == async_totals == {"铅笔": 20, "橡皮": 8}
    print("同步脚本汇总：", sync_totals)
    print("asyncio 任务汇总：", async_totals)

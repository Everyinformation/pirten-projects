from __future__ import annotations

import csv
import io
import json
import sys
from collections.abc import Iterator
from pathlib import Path

# 优先导入本仓库 src/ 下的 AnyIO。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import anyio

INVENTORY = """商品,库存,目标库存
咖啡豆,2,5
牛奶,12,12
纸杯,35,100
吸管,120,100
滤纸,8,20
"""


def restock_items() -> Iterator[dict[str, str | int]]:
    with io.StringIO(INVENTORY, newline="") as source:
        for row in csv.DictReader(source):
            shortage = int(row["目标库存"]) - int(row["库存"])
            if shortage > 0:
                yield {"商品": row["商品"], "补货量": shortage}


async def main() -> None:
    # 每批最多两种商品，每行输出一个 JSON 数组。
    async for batch in anyio.itertools.batched(restock_items(), 2):
        print(json.dumps(batch, ensure_ascii=False))


if __name__ == "__main__":
    anyio.run(main)

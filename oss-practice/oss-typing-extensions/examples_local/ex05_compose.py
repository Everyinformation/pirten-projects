"""读取内存中的库存 CSV，复用示例 04 的补货逻辑，输出 JSON。"""

import csv
import io
import json
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from typing_extensions import Writer

from examples_local.ex04_real import StockItem, plan_restock


SAMPLE_CSV = """name,on_hand,target,pack_size
签字笔,5,24,12
文件夹,7,10,
订书机,4,4,
"""


def read_stock(source: Iterable[str]) -> list[StockItem]:
    reader = csv.DictReader(source)
    missing = StockItem.__required_keys__.difference(reader.fieldnames or ())
    if missing:
        raise ValueError(f"CSV 缺少必填列 {', '.join(sorted(missing))}")

    stock: list[StockItem] = []
    for row in reader:
        item: StockItem = {
            "name": row["name"],
            "on_hand": int(row["on_hand"]),
            "target": int(row["target"]),
        }
        if row.get("pack_size"):
            item["pack_size"] = int(row["pack_size"])
        stock.append(item)
    return stock


def write_report(stock: list[StockItem], output: Writer[str]) -> None:
    # 将 NamedTuple 转为字典，让 JSON 保留每个字段的名称。
    rows = [line._asdict() for line in plan_restock(stock)]
    json.dump(rows, output, ensure_ascii=False, indent=2)
    output.write("\n")


if __name__ == "__main__":
    with io.StringIO(SAMPLE_CSV, newline="") as source:
        write_report(read_stock(source), sys.stdout)

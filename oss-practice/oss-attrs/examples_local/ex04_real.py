"""根据文具店的库存盘点表，按整包采购生成补货清单。"""

import csv
import sys
from io import StringIO
from pathlib import Path

# 优先从本项目的 src 目录导入 attrs 和 attr。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from attrs import field, frozen, validators


@frozen
class StockItem:
    product: str = field(converter=str.strip, validator=validators.min_len(1))
    stock: int = field(converter=int, validator=validators.ge(0))
    target: int = field(converter=int, validator=validators.ge(0))
    pack_size: int = field(converter=int, validator=validators.gt(0))

    def packs_needed(self) -> int:
        """按整包向上取整，确保补货后达到目标库存。"""
        shortage = max(0, self.target - self.stock)
        return (shortage + self.pack_size - 1) // self.pack_size


def print_restock_plan(csv_text: str) -> None:
    total = 0
    print("文具店补货清单")
    for row in csv.DictReader(StringIO(csv_text)):
        item = StockItem(**row)
        packs = item.packs_needed()
        if packs == 0:
            continue

        units = packs * item.pack_size
        total += units
        print(f"{item.product} 订 {packs} 包，每包 {item.pack_size} 件，共 {units} 件")

    print(f"合计采购 {total} 件")


if __name__ == "__main__":
    # 模拟从库存系统导出的 CSV，所有数据均为虚构。
    inventory = """product,stock,target,pack_size
 铅笔 ,7,30,10
信封,20,20,10
橡皮,12,32,5
便签本,40,30,10
"""
    print_restock_plan(inventory)

"""根据模拟库存和采购包装规格，生成办公用品补货清单。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from typing_extensions import NamedTuple, NotRequired, TypedDict


class StockItem(TypedDict):
    name: str
    on_hand: int
    target: int
    pack_size: NotRequired[int]  # 每包件数，省略时按单件采购


class RestockLine(NamedTuple):
    name: str
    shortage: int
    quantity: int


def plan_restock(stock: list[StockItem]) -> list[RestockLine]:
    plan: list[RestockLine] = []
    for item in stock:
        shortage = item["target"] - item["on_hand"]
        if shortage <= 0:
            continue

        pack_size = item.get("pack_size", 1)
        if pack_size <= 0:
            raise ValueError(f"{item['name']} 的每包件数必须大于 0")

        # 整包采购时向上取整，确保补货后达到目标库存。
        packs = (shortage + pack_size - 1) // pack_size
        plan.append(RestockLine(item["name"], shortage, packs * pack_size))
    return plan


if __name__ == "__main__":
    stock: list[StockItem] = [
        {"name": "签字笔", "on_hand": 5, "target": 24, "pack_size": 12},
        {"name": "文件夹", "on_hand": 7, "target": 10},
        {"name": "订书机", "on_hand": 4, "target": 4},
    ]
    plan = plan_restock(stock)
    for line in plan:
        print(f"{line.name} 缺 {line.shortage} 件，建议补货 {line.quantity} 件")
    total = sum(line.quantity for line in plan)
    print(f"合计 {len(plan)} 种商品，补货 {total} 件")

"""根据办公用品库存生成补货清单。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from iniconfig import IniConfig


INVENTORY = """[黑色签字笔]
stock = 3
target = 20

[订书机]
stock = 5
target = 8

[文件夹]
stock = 7
threshold = 10  # 用量较大，提前补货
target = 15
"""


def restock_list(inventory: IniConfig) -> dict[str, int]:
    """库存低于阈值时，计算补到目标库存所需的数量。"""
    orders = {}
    for item in inventory:
        stock = int(item["stock"])
        target = int(item["target"])
        threshold = item.get("threshold", default=5, convert=int)
        if stock < 0 or threshold < 0 or threshold > target:
            raise ValueError(f"{item.name} 的库存和阈值须非负，且阈值不能高于目标库存")
        if stock < threshold:
            orders[item.name] = target - stock
    return orders


def main() -> None:
    inventory = IniConfig.parse("inventory.ini", data=INVENTORY)
    orders = restock_list(inventory)
    print("办公用品补货清单")
    for name, quantity in orders.items():
        print(f"{name}  {quantity} 件")
    print(f"合计 {len(orders)} 种，{sum(orders.values())} 件")


if __name__ == "__main__":
    main()

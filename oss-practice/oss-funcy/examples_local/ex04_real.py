"""用虚构的文具店库存生成补货清单。所有数量均以件为单位。"""

import sys
from pathlib import Path


def restock_item(item):
    # 已下单但尚未到货的商品也计入库存，避免重复采购。
    needed = item["target"] - item["stock"] - item["incoming"]
    if needed <= 0:
        return None
    return {"name": item["name"], "quantity": needed}


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import lkeep, pluck, where

    inventory = [
        {"name": "铅笔", "active": True, "stock": 8, "incoming": 5, "target": 30},
        {"name": "橡皮", "active": True, "stock": 6, "incoming": 4, "target": 10},
        {"name": "笔记本", "active": True, "stock": 3, "incoming": 0, "target": 12},
        {"name": "直尺", "active": True, "stock": 15, "incoming": 0, "target": 10},
        {"name": "旧款笔袋", "active": False, "stock": 0, "incoming": 0, "target": 5},
    ]

    active_items = where(inventory, active=True)
    orders = lkeep(restock_item, active_items)
    total = sum(pluck("quantity", orders))

    assert orders == [{"name": "铅笔", "quantity": 17}, {"name": "笔记本", "quantity": 9}]
    assert total == 26

    print("文具店补货清单")
    for order in orders:
        print(f"{order['name']} 补货 {order['quantity']} 件")
    print(f"合计 {len(orders)} 种，{total} 件")


if __name__ == "__main__":
    main()

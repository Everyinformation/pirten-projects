"""根据文具店的模拟库存生成补货清单和采购预算。"""

import sys
from decimal import Decimal
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import SEPARATING_LINE, tabulate


def restock_report(inventory):
    rows = []
    total_qty = 0
    total_cost = Decimal("0.00")
    for item, stock, target, price in inventory:
        qty = target - stock
        if qty <= 0:
            continue
        cost = qty * price
        rows.append([item, stock, target, qty, price, cost])
        total_qty += qty
        total_cost += cost

    if not rows:
        return "库存均已达到目标，无需补货。"

    rows.sort(key=lambda row: row[3], reverse=True)
    rows.append(SEPARATING_LINE)
    rows.append(["Total", None, None, total_qty, None, total_cost])
    return tabulate(
        rows,
        headers=["Item", "Stock", "Target", "Order", "Unit (CNY)", "Cost (CNY)"],
        tablefmt="psql",
        floatfmt=".2f",
    )


if __name__ == "__main__":
    # 商品、现有库存、目标库存、采购单价（元）
    inventory = [
        ("Pen", 2, 20, Decimal("1.50")),
        ("Book", 10, 15, Decimal("12.75")),
        ("Eraser", 5, 15, Decimal("0.80")),
        ("Ruler", 12, 10, Decimal("2.00")),
    ]
    print(restock_report(inventory))

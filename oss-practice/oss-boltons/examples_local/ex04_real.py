"""从文具店当天的 JSON Lines 订单明细生成销售日报。"""

import sys
from decimal import Decimal
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 boltons。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from boltons.dictutils import OrderedMultiDict
from boltons.jsonutils import JSONLIterator
from boltons.tableutils import Table


# 虚构的订单明细，每行记录一种商品的数量和成交单价（元）。
ORDERS = """\
{"status": "paid", "sku": "PEN", "qty": 2, "price": "3.50"}
{"status": "paid", "sku": "NOTE", "qty": 1, "price": "12.80"}
{"status": "cancelled", "sku": "NOTE", "qty": 5, "price": "12.80"}
{"status": "paid", "sku": "PEN", "qty": 1, "price": "3.20"}
"""


def sales_report(stream):
    """按商品汇总已付款明细，返回含合计行的表格。"""
    paid = OrderedMultiDict()
    for order in JSONLIterator(stream):
        if order["status"] == "paid":
            paid.add(order["sku"], order)

    rows = []
    total_qty = 0
    total_amount = Decimal("0.00")
    for sku, orders in paid.todict(multi=True).items():
        # 同一商品可能有不同成交价，先逐行算金额再求和。
        qty = sum(item["qty"] for item in orders)
        amount = sum(item["qty"] * Decimal(item["price"]) for item in orders)
        rows.append([sku, qty, f"{amount:.2f}"])
        total_qty += qty
        total_amount += amount

    rows.append(["TOTAL", total_qty, f"{total_amount:.2f}"])
    return Table(rows, headers=["SKU", "Qty", "Sales"])


def main():
    report = sales_report(StringIO(ORDERS))
    assert report[0] == ["PEN", 3, "10.20"]
    assert report[1] == ["NOTE", 1, "12.80"]
    assert report[-1] == ["TOTAL", 4, "23.00"]
    print("文具店销售日报（仅已付款，金额单位为元）")
    print(report.to_text())


if __name__ == "__main__":
    main()

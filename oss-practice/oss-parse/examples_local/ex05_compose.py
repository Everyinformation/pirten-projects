"""用 csv 读取订单，用 parse 提取商品明细，再用 Counter 汇总件数。"""

import csv
import sys
from collections import Counter
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 parse。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse


# 虚构的 CSV 订单，每个带引号的明细字段可以包含多种商品。
ORDERS = """order_id,items
A01,"铅笔×2, 笔记本×1"
A02,"橡皮×2, 铅笔×3"
A03,"笔记本×2"
"""


def count_items(csv_file):
    totals = Counter()
    for row in csv.DictReader(csv_file):
        for match in parse.findall("{item:w}×{qty:d}", row["items"]):
            totals[match["item"]] += match["qty"]
    return totals


def main():
    with StringIO(ORDERS) as csv_file:
        totals = count_items(csv_file)
    for item, qty in totals.most_common():
        print(f"{item} {qty} 件")
    print(f"合计 {sum(totals.values())} 件")


if __name__ == "__main__":
    main()

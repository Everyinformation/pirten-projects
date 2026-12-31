"""用标准库汇总模拟 CSV 销售记录，再用 tabulate 显示销量排行。"""

import csv
import sys
from collections import Counter
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import tabulate


def sales_report(csv_text):
    units = Counter()
    for row in csv.DictReader(StringIO(csv_text)):
        units[row["item"]] += int(row["qty"])

    total = sum(units.values())
    if not total:
        return "暂无销量。"

    rows = [(item, qty, qty / total) for item, qty in units.most_common()]
    return tabulate(
        rows,
        headers=["Rank", "Item", "Units", "Share"],
        showindex=range(1, len(rows) + 1),
        tablefmt="outline",
        floatfmt=".1%",
        numalign="right",
    )


if __name__ == "__main__":
    sales_csv = """item,qty
Book,3
Pen,8
Eraser,4
Pen,7
Book,2
Eraser,6
"""
    print(sales_report(sales_csv))

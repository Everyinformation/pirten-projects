"""用 Funcy 和标准库汇总虚构的 CSV 销售记录。"""

import csv
import sys
from collections import Counter
from io import StringIO
from operator import itemgetter
from pathlib import Path


SALES_CSV = """product,quantity,status
铅笔,3,已完成
笔记本,4,已完成
橡皮,8,已取消
铅笔,5,已完成
橡皮,2,已完成
"""


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import compose, where

    # DictReader 读出的数量是字符串，先取出该列，再转为整数。
    quantity = compose(int, itemgetter("quantity"))
    sales = Counter()
    with StringIO(SALES_CSV) as stream:
        rows = csv.DictReader(stream)
        for row in where(rows, status="已完成"):
            sales[row["product"]] += quantity(row)

    assert sales == {"铅笔": 8, "笔记本": 4, "橡皮": 2}
    print("已完成订单销量排行")
    for product, count in sales.most_common():
        print(f"{product} {count} 件")
    print(f"合计 {sum(sales.values())} 件")


if __name__ == "__main__":
    main()

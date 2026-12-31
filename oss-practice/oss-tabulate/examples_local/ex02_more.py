"""从字典键生成表头，设置网格、列对齐和单价格式。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import tabulate


if __name__ == "__main__":
    rows = [
        {"Item": "Pen", "Qty": 2, "Price": 1.5},
        {"Item": "Book", "Qty": 10, "Price": 12.75},
        {"Item": "Eraser", "Qty": 5, "Price": 0.8},
    ]
    table = tabulate(
        rows,
        headers="keys",
        tablefmt="grid",
        colalign=("left", "center", "right"),
        floatfmt=".2f",
    )
    print(table)

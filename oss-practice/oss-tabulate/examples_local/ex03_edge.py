"""观察空表、缺失值、Markdown 特殊字符和不匹配的表头。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import tabulate


if __name__ == "__main__":
    print("1. 空输入")
    print("无表头", repr(tabulate([])))
    print(tabulate([], headers=["Item", "Qty"], tablefmt="grid"))

    print("\n2. 缺失值、空字符串和零")
    rows = [["Pen", None], ["Book", ""], ["Eraser", 0]]
    print(tabulate(rows, headers=["Item", "Qty"], tablefmt="grid", missingval="N/A"))

    print("\n3. Markdown 单元格中的竖线")
    print(tabulate([["Pen", "red|blue"]], headers=["Item", "Color"], tablefmt="github"))

    print("\n4. 字典行搭配列名列表")
    try:
        tabulate([{"item": "Pen", "qty": 2}], headers=["Item", "Qty"])
    except ValueError as exc:
        print(type(exc).__name__, exc)

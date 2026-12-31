"""用默认格式打印商品、数量和单价。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import tabulate


if __name__ == "__main__":
    rows = [
        ["Pen", 2, 1.5],
        ["Book", 10, 12.75],
        ["Eraser", 5, 0.8],
    ]
    print(tabulate(rows))

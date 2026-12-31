"""分别设置表头和数据的换行宽度，并演示逐行垂直对齐。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import tabulate


if __name__ == "__main__":
    rows = [
        ["Pen", "Pack in sets of ten and seal each bag", 30],
        ["Book", "Protect each cover with a paper sleeve", 12],
        ["Eraser", "Keep dry and store out of direct light", 8],
    ]
    table = tabulate(
        rows,
        headers=["Item", "Packing notes", "Units left"],
        tablefmt="grid",
        headersglobalalign="center",
        maxheadercolwidths=[None, 7, 5],
        maxcolwidths=[None, 13, None],
        # 每个值对应一条商品记录，控制短单元格在多行中的位置。
        rowalign=("top", "center", "bottom"),
    )
    print(table)

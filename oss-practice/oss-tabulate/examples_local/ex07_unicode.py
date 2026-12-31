"""对比中英文和全角商品名的 Unicode 码点数与终端显示宽度。"""

import sys
import unicodedata
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录中的 tabulate。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tabulate import WIDE_CHARS_MODE, tabulate


def estimated_width(text):
    """仅针对本例的 ASCII、汉字和全角字符估算终端占格数。"""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


if __name__ == "__main__":
    names = ["Pen", "铅笔", "A4纸", "Ａ４纸"]
    rows = [(name, len(name), estimated_width(name)) for name in names]
    print(f"WIDE_CHARS_MODE = {WIDE_CHARS_MODE}")
    print(tabulate(rows, headers=["商品", "码点数", "估算占格数"], tablefmt="github"))

"""区分 Unicode 码点、字素簇和终端显示列，并模拟一次退格。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def main():
    text = "程序员e\u0301👩\u200d💻"
    clusters = list(w.iter_graphemes(text))
    print(f"原文 {text}")
    print(f"码点数 {len(text)}  字素簇数 {len(clusters)}  显示列数 {w.wcswidth(text)}")

    for cluster in clusters:
        codes = " ".join(f"U+{ord(char):04X}" for char in cluster)
        print(f"{cluster}  {w.wcswidth(cluster)} 列  {codes}")

    # 从行尾退格时，按字素簇边界删除整个 emoji。
    start = w.grapheme_boundary_before(text, len(text))
    print(f"退格后 {text[:start]}")


if __name__ == "__main__":
    main()

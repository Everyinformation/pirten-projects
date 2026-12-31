"""根据模拟的构建产物大小，生成一份彩色体积检查报告。"""

import sys
from collections import Counter
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 colorama。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import Fore, Style, colorama_text


# 文件名、实际大小、大小上限，单位均为 KiB。
ARTIFACTS = [
    ("app.js", 156, 200),
    ("theme.css", 46, 50),
    ("banner.png", 328, 300),
    ("logo.svg", 8, 20),
]


def print_report(artifacts):
    counts = Counter()
    print("构建产物体积检查（模拟数据）")
    for name, size, limit in artifacts:
        if size > limit:
            status, color = "超限", Fore.RED
        elif size >= limit * 0.9:
            status, color = "预警", Fore.YELLOW
        else:
            status, color = "正常", Fore.GREEN

        counts[status] += 1
        label = f"{color}[{status}]{Style.RESET_ALL}"
        print(f"{label} {name}  {size}/{limit} KiB")

    print(f"汇总：正常 {counts['正常']} 项，预警 {counts['预警']} 项，超限 {counts['超限']} 项")


if __name__ == "__main__":
    with colorama_text():
        print_report(ARTIFACTS)

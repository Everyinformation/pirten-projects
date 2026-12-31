"""用三个可选的文件分块大小演示数字和列表的格式化选项。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import format_size
from humanfriendly.text import concatenate


def main():
    sizes = (1_000_000, 1_500_000, 2_250_000)
    print("默认显示", concatenate(format_size(n) for n in sizes))

    # 固定小数位，然后逐项调整列表的连接词和标点。
    labels = [format_size(n, keep_width=True) for n in sizes]
    print("保留两位小数", concatenate(labels))
    print("改用 or", concatenate(labels, conjunction="or"))
    print("在 or 前加逗号", concatenate(labels, conjunction="or", serial_comma=True))


if __name__ == "__main__":
    main()

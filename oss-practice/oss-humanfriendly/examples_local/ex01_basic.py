"""用 humanfriendly 解析并显示文件大小和时长。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import format_size, format_timespan, parse_size, parse_timespan


def main():
    num_bytes = parse_size("16G")
    print("16G =", num_bytes, "bytes")
    print("十进制显示", format_size(num_bytes))
    print("二进制显示", format_size(num_bytes, binary=True))

    seconds = parse_timespan("1.5m")
    print("1.5m =", seconds, "seconds")
    print("时长显示", format_timespan(seconds))


if __name__ == "__main__":
    main()

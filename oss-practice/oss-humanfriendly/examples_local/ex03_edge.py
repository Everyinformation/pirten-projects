"""观察文件大小和时长解析器如何处理边界输入。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从本项目根目录导入 humanfriendly。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanfriendly import InvalidSize, InvalidTimespan, parse_size, parse_timespan


def main():
    # 用 repr 显示空字符串、空格和制表符。
    for text in ("", " \t ", "0", "-1 KB", "1 XB", "1\tKiB", "1 KiB!"):
        try:
            num_bytes = parse_size(text)
        except InvalidSize:
            print(f"parse_size({text!r}) -> InvalidSize")
        else:
            print(f"parse_size({text!r}) -> {num_bytes} bytes")

    for text in ("1h 30m", "1.5h"):
        try:
            seconds = parse_timespan(text)
        except InvalidTimespan:
            print(f"parse_timespan({text!r}) -> InvalidTimespan")
        else:
            print(f"parse_timespan({text!r}) -> {seconds} seconds")


if __name__ == "__main__":
    main()

"""观察空输入、特殊字符和不完整的 ANSI 颜色序列如何被处理。"""

import sys
from io import StringIO
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 colorama。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import AnsiToWin32, Fore, Style


def strip_ansi(*chunks):
    buffer = StringIO()
    stream = AnsiToWin32(buffer, strip=True, convert=False).stream
    for chunk in chunks:
        stream.write(chunk)
    return buffer.getvalue()


if __name__ == "__main__":
    text = "你好，世界！\t✓\n"
    print("空字符串", repr(strip_ansi("")))
    print("仅样式码", repr(strip_ansi(Fore.RED + Style.RESET_ALL)))
    print("带颜色的文本", repr(strip_ansi(Fore.RED + text + Style.RESET_ALL)))

    # Fore.RED 是 "\x1b[31m"，把末尾的 m 留到下一次写入。
    print("缺少结束字母", repr(strip_ansi(Fore.RED[:-1])))
    print("分两次写入", repr(strip_ansi(Fore.RED[:-1], "m" + text + Style.RESET_ALL)))

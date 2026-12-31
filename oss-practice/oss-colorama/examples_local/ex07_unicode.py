"""给 Unicode 文本着色，再检查移除 ANSI 序列后是否保留原始码位。"""

import sys
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import AnsiToWin32, Fore, Style


def strip_ansi(colored):
    buffer = StringIO()
    stream = AnsiToWin32(buffer, strip=True, convert=False).stream
    stream.write(colored)
    return buffer.getvalue()


if __name__ == "__main__":
    samples = [
        (Fore.CYAN, "你好，Colorama！"),
        (Fore.GREEN, "Café"),          # 预组字符 é
        (Fore.YELLOW, "Cafe\u0301"),  # e 加组合重音符
        (Fore.MAGENTA, "👩\u200d💻"),  # 零宽连接符连接两个表情
    ]
    console = AnsiToWin32(sys.stdout).stream
    for color, text in samples:
        colored = color + text + Style.RESET_ALL
        plain = strip_ansi(colored)
        print(f"{colored}  码位数={len(plain)}  与原文相同={plain == text}", file=console)

"""关闭全局流包装，分别为两条输出流配置 ANSI 处理方式。"""

import sys
from io import StringIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import AnsiToWin32, Fore, deinit, init


if __name__ == "__main__":
    original_stdout, original_stderr = sys.stdout, sys.stderr
    init(wrap=False)
    try:
        print("stdout 保持原样", sys.stdout is original_stdout)
        print("stderr 保持原样", sys.stderr is original_stderr)

        # 同一条消息分别写入保留颜色码和只保留文字的内存流。
        message = Fore.CYAN + "同步完成"
        for strip in (False, True):
            buffer = StringIO()
            stream = AnsiToWin32(
                buffer, convert=False, strip=strip, autoreset=True
            ).stream
            stream.write(message)
            print(f"strip={strip} -> {buffer.getvalue()!r}")
    finally:
        deinit()

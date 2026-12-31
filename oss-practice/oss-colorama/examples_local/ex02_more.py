"""用 init 的 autoreset 和 strip 参数让同一行中只有标签带颜色。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 colorama。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import Fore, deinit, init


if __name__ == "__main__":
    init(autoreset=True, strip=False)
    try:
        sys.stdout.write(Fore.YELLOW + "[提示]")
        # 上一次 write() 已自动重置样式。
        sys.stdout.write(" 请保存进度。\n")
    finally:
        deinit()

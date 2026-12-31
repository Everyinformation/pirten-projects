"""用 Colorama 设置前景色、背景色和亮度，再恢复默认样式。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 colorama。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from colorama import Back, Fore, Style, just_fix_windows_console


if __name__ == "__main__":
    just_fix_windows_console()
    print(Fore.GREEN + "绿色文字" + Style.RESET_ALL)
    print(Back.BLUE + Fore.WHITE + Style.BRIGHT + "蓝底亮白字" + Style.RESET_ALL)
    print("已恢复默认样式")

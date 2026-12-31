"""用 width() 比较不同制表位间距和控制符处理方式。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def main():
    text = "中\tA"
    print(f"wcswidth({text!r}) = {w.wcswidth(text)}")

    # “中”占 2 列，制表符让光标跳到下一个制表位，最后的 A 占 1 列。
    for mode in ("parse", "ignore"):
        for size in (4, 8):
            columns = w.width(text, control_codes=mode, tabsize=size)
            print(f"width({text!r}, control_codes={mode!r}, tabsize={size}) = {columns}")


if __name__ == "__main__":
    main()

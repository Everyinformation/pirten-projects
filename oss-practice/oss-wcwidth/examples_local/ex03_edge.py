"""比较空输入、零宽字符和换行符的测宽结果，并演示两种异常。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def main():
    accented = "e\u0301"
    multiline = "A\nB"

    # 用 !a 显示转义形式，便于看清不可见字符和组合符号。
    for text in ("", "\x00", "\u0301", accented, multiline):
        print(f"{text!a}  wcswidth = {w.wcswidth(text)}  width = {w.width(text)}")

    # 看起来是一个字母，实际由两个码点组成。
    try:
        w.wcwidth(accented)
    except TypeError as exc:
        print(f"wcwidth({accented!a}) -> {type(exc).__name__}: {exc}")

    # 严格模式下，换行会触发异常。
    try:
        w.width(multiline, control_codes="strict")
    except ValueError as exc:
        print(f"width({multiline!a}, control_codes='strict') -> {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    main()

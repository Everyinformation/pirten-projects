"""比较 Python 字符串长度和终端显示宽度。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def main():
    for char in ("A", "中"):
        print(f"wcwidth({char!r}) = {w.wcwidth(char)}")

    # 最后一项由字母 e 和组合重音符号构成。
    for text in ("AB", "中文", "e\u0301"):
        print(f"{text!r}  len = {len(text)}  wcswidth = {w.wcswidth(text)}")

    print("右对齐到 6 列", w.rjust("中文", 6, "."))


if __name__ == "__main__":
    main()

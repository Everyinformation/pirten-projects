"""演示歧义字符宽度和终端修正选项对测宽、对齐的影响。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def show(text, **options):
    # 测宽和排版使用同一组选项，确保填充量与测得的宽度一致。
    columns = w.width(text, **options)
    padded = w.rjust(text, 6, ".", **options)
    print(f"{text!r}  {options}  宽度 {columns} 列  右对齐 {padded!r}")


def main():
    # ① 属于东亚宽度有歧义的字符。
    show("①A", ambiguous_width=1)
    show("①A", ambiguous_width=2)

    # 显式指定 VTE，使用库内置的终端修正表。
    show("☰A", term_program=False)
    show("☰A", term_program="vte")


if __name__ == "__main__":
    main()

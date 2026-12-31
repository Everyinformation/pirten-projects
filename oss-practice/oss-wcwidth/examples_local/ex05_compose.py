"""组合 textwrap 和 wcwidth，为终端帮助文本添加缩进并检查行宽。"""

import sys
import textwrap
from pathlib import Path

# 直接运行脚本时，优先导入项目根目录下的 wcwidth 包。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import wcwidth as w


def main():
    text = "按 Enter 保存，按 Esc 取消。"
    prefix = "> "
    limit = 18
    body_width = limit - w.width(prefix)

    # 两种折行方式使用相同的宽度参数，再由标准库统一添加前缀。
    for label, wrap in (("textwrap.wrap", textwrap.wrap), ("wcwidth.wrap", w.wrap)):
        lines = wrap(text, width=body_width)
        block = textwrap.indent("\n".join(lines), prefix)
        print(f"{label}（含前缀上限 {limit} 列）")
        for line in block.splitlines():
            print(f"{w.width(line):2} 列  {line}")


if __name__ == "__main__":
    main()

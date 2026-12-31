"""用 pycparser 解析一个 C 函数并打印语法树。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser


if __name__ == "__main__":
    source = "int inc(int x) { return x + 1; }"
    tree = CParser().parse(source, filename="example.c")
    tree.show(attrnames=True, showemptyattrs=False, showcoord=True)

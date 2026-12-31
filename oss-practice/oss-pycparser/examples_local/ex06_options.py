"""对比 C 代码生成器的括号选项，并查看表达式的左右子树。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser
from pycparser.c_generator import CGenerator


if __name__ == "__main__":
    source = "int result = 2 * 3 - (8 - 5);"
    tree = CParser().parse(source)

    for reduce_parentheses in (False, True):
        generator = CGenerator(reduce_parentheses=reduce_parentheses)
        print(f"reduce_parentheses={reduce_parentheses}")
        print(generator.visit(tree).strip())

    # nodenames 显示子节点在父节点中的字段名，便于核对运算分组。
    print("初始化表达式")
    tree.ext[0].init.show(offset=2, nodenames=True, attrnames=True)

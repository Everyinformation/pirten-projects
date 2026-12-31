"""比较 C 字符串中的中文和 Unicode 转义，检查中文标识符的支持情况。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser
from pycparser.c_generator import CGenerator
from pycparser.c_parser import ParseError


if __name__ == "__main__":
    # 用 Python 原始字符串保留反斜杠，让 C 解析器看到 \u 转义。
    source = r'''const char *direct = u8"你好";
const char *escaped = u8"\u4F60\u597D";
'''
    parser = CParser()
    tree = parser.parse(source, filename="strings.c")

    print("AST 中的字符串")
    for decl in tree.ext:
        print(f"{decl.name}  {decl.init.type}  {decl.init.value}")

    print("重新生成的 C 代码")
    print(CGenerator().visit(tree).strip())

    print("中文标识符")
    try:
        result = parser.parse("int 温度 = 25;", filename="identifier.c")
    except ParseError as error:
        print("ParseError", error)
    else:
        print(result.ext[0].name)

"""观察空输入、相邻字符串和错误输入的解析结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser
from pycparser.c_parser import ParseError


if __name__ == "__main__":
    parser = CParser()

    empty = parser.parse("", filename="empty.c")
    print("空输入的顶层节点数", len(empty.ext))

    # 用 Python 原始字符串把 \x41 原样传给 C 解析器。
    source = r'const char *s = "\x41" "B";'
    tree = parser.parse(source, filename="string.c")
    literal = tree.ext[0].init
    print("相邻字符串", literal.type, literal.value)

    for filename, source in [
        ("octal.c", "int n = 09;"),
        ("paren.c", "int x = (1 + 2;"),
    ]:
        try:
            parser.parse(source, filename=filename)
        except ParseError as error:
            print("ParseError", error)
        else:
            raise AssertionError(f"{filename} 应触发 ParseError")

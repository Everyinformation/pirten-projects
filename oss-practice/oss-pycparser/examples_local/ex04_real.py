"""列出 C 函数体中按名称调用的函数及其源码位置。"""

import argparse
import sys
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser, c_ast, parse_file
from pycparser.c_parser import ParseError


SAMPLE = """int read_percent(void);
void show_percent(int level);
void warn_low(void);

static void update_display(int level) {
    show_percent(level);
    if (level < 15) {
        warn_low();
    }
}

void refresh(void) {
    update_display(read_percent());
}
"""


class CallReporter(c_ast.NodeVisitor):
    def __init__(self, caller):
        self.caller = caller

    def visit_FuncCall(self, node):
        if isinstance(node.name, c_ast.ID):
            print(f"{node.coord}  {self.caller} -> {node.name.name}")
        # 继续遍历实参，避免遗漏 update_display(read_percent()) 中的内层调用。
        self.generic_visit(node)


def report_calls(tree):
    for item in tree.ext:
        if isinstance(item, c_ast.FuncDef):
            CallReporter(item.decl.name).visit(item.body)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "filename", nargs="?", help="已预处理的 UTF-8 C 文件，省略时使用内置示例"
    )
    args = cli.parse_args()
    try:
        if args.filename:
            tree = parse_file(args.filename, use_cpp=False, encoding="utf-8")
        else:
            tree = CParser().parse(SAMPLE, filename="battery.c")
    except (OSError, UnicodeError, ParseError) as error:
        cli.error(str(error))
    report_calls(tree)

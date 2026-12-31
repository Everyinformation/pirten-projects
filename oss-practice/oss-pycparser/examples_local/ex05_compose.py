"""用 Counter 汇总 C 源码中的调用点，用 json 输出统计报告。"""

import json
import sys
from collections import Counter
from pathlib import Path

# 直接运行脚本时，优先导入本仓库的 pycparser。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pycparser import CParser, c_ast


SAMPLE = """int read_percent(void);
void show_percent(int level);
void warn_low(void);

void init_display(void) {
    show_percent(read_percent());
}

void refresh(void) {
    int level = read_percent();
    show_percent(level);
    if (level < 15) {
        warn_low();
    }
}
"""


class CallCounter(c_ast.NodeVisitor):
    def __init__(self):
        self.counts = Counter()

    def visit_FuncCall(self, node):
        if isinstance(node.name, c_ast.ID):
            self.counts[node.name.name] += 1
        # 嵌套调用也各算一个调用点。
        self.generic_visit(node)


if __name__ == "__main__":
    tree = CParser().parse(SAMPLE)
    visitor = CallCounter()
    visitor.visit(tree)
    report = {
        "total_sites": visitor.counts.total(),
        "by_name": visitor.counts,
    }
    print(json.dumps(report, indent=2, sort_keys=True))

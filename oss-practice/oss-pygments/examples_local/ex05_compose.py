"""用 Pygments 和 Counter 统计 Python 关键字，输出 JSON 报告。"""

import json
import sys
from collections import Counter
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent
sys.path.insert(0, str(EXAMPLES.parent))

from pygments import lex
from pygments.lexers import PythonLexer
from pygments.token import Keyword


def count_keywords(code):
    # 包含 Keyword.Namespace 等子类型，跳过注释和字符串。
    return Counter(
        value for token_type, value in lex(code, PythonLexer())
        if token_type in Keyword
    )


if __name__ == "__main__":
    source = EXAMPLES / "ex02_more.py"
    counts = count_keywords(source.read_text(encoding="utf-8"))
    report = {
        "file": source.name,
        "keywords": counts,
        "total": sum(counts.values()),
    }
    print(json.dumps(report, indent=2, sort_keys=True))

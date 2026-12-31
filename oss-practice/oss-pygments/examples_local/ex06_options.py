"""给摘录的 Python 代码保留原行号，标出重点行和 token 类型。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer


if __name__ == "__main__":
    code = "x = 42\nprint(x)\n"
    formatter = HtmlFormatter(
        linenos="inline",
        linenostart=41,
        hl_lines=[2],  # 按片段内的位置计数，第二行显示为第 42 行。
        classprefix="src-",
        debug_token_types=True,
    )
    print(highlight(code, PythonLexer(), formatter), end="")

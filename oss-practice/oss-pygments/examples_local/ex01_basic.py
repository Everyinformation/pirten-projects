"""用本地 Pygments 将一行 Python 代码高亮为 HTML。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 pygments。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer


if __name__ == "__main__":
    code = "print(42)\n"
    html = highlight(code, PythonLexer(), HtmlFormatter())
    print(html, end="")

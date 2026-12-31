"""观察空输入、HTML 特殊字符和未知语言别名的处理结果。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 pygments。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pygments import highlight, lex
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer, TextLexer, get_lexer_by_name
from pygments.util import ClassNotFound


if __name__ == "__main__":
    # 打印 token 列表，让自动补上的换行符可见。
    print("空输入（默认）", list(lex("", PythonLexer())))
    print("空输入（ensurenl=False）", list(lex("", PythonLexer(ensurenl=False))))

    # 用纯文本词法分析器单独观察 HTML 转义。
    text = '中文 <tag> & "ok"\n'
    html = highlight(text, TextLexer(), HtmlFormatter(nowrap=True))
    print("HTML 转义", html, end="")

    try:
        get_lexer_by_name("missing-demo-lexer")
    except ClassNotFound as exc:
        print(type(exc).__name__, exc)

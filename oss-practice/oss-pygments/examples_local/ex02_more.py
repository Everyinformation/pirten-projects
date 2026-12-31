"""对 SQL 分词一次，分别输出纯文本和 HTML 片段。"""

import sys
from pathlib import Path

# 直接运行脚本时，优先从项目根目录导入 pygments。
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pygments import format, lex
from pygments.formatters import get_formatter_by_name
from pygments.lexers import get_lexer_by_name


if __name__ == "__main__":
    code = "select 'from' as demo;\n"
    lexer = get_lexer_by_name("sql")
    lexer.add_filter("keywordcase", case="upper")

    # 两个格式化器要读取同一批 token，先把迭代结果保存下来。
    tokens = list(lex(code, lexer))
    text = get_formatter_by_name("text")
    html = get_formatter_by_name("html", nowrap=True)
    print(format(tokens, text), end="")
    print(format(tokens, html), end="")

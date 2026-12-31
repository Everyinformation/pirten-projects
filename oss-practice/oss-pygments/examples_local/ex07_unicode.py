"""对含中文标识符和 emoji 的 UTF-8 源码分词并生成 HTML。"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pygments import format, lex
from pygments.formatters import HtmlFormatter
from pygments.lexers import PythonLexer


if __name__ == "__main__":
    code = 'def 提示(消息):\n    return "💡 建议：" + 消息  # 添加前缀\n'
    data = code.encode("utf-8")
    print(f"{len(code)} 个码点，{len(data)} 个 UTF-8 字节")

    tokens = list(lex(data, PythonLexer(encoding="utf-8")))
    for token_type, value in tokens:
        if not value.isascii():
            print(token_type, repr(value))

    # 仅上面的列表筛选非 ASCII 文本，生成 HTML 时保留全部 token。
    print(format(tokens, HtmlFormatter(nowrap=True)), end="")

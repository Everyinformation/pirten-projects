"""为本地源码生成带行号链接的 HTML 预览页，便于离线审阅。"""

import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parent
sys.path.insert(0, str(EXAMPLES.parent))

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename


def render_preview(source):
    code = source.read_text(encoding="utf-8")
    # 保留首尾空行，让预览中的行号与源文件一致。
    lexer = get_lexer_for_filename(source.name, code, stripnl=False)
    formatter = HtmlFormatter(
        full=True,
        title=source.name,
        encoding="utf-8",
        linenos="inline",
        lineanchors="L",
        anchorlinenos=True,
    )
    return highlight(code, lexer, formatter)


if __name__ == "__main__":
    source = EXAMPLES / "ex01_basic.py"
    output = EXAMPLES / "ex04_preview.html"
    output.write_bytes(render_preview(source))
    print(f"已生成 {output.name}，点击行号可定位到 {source.name} 的对应行。")

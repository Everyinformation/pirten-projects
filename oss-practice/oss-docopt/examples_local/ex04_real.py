"""统计文本的行数、词数和字符数。默认显示全部三项。

Usage:
  ex04_real.py [options] [--] [<text>]

省略 <text> 时使用示例文本，传入 - 时从标准输入读取。

Options:
  -l --lines  统计行数
  -w --words  按空白分隔统计词数
  -m --chars  统计字符数，包含空白和换行
  -h --help   显示帮助
"""

import sys
from pathlib import Path


SAMPLE = "Build passed\nTests passed"


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    args = docopt(__doc__)
    text = args["<text>"]
    if text is None:
        text = SAMPLE
    elif text == "-":
        text = sys.stdin.read()

    show_all = not (args["--lines"] or args["--words"] or args["--chars"])
    if show_all or args["--lines"]:
        print("行数", len(text.splitlines()))
    if show_all or args["--words"]:
        print("词数", len(text.split()))
    if show_all or args["--chars"]:
        print("字符数", len(text))

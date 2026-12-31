"""Usage: ex03_edge.py [--sep=TEXT] [--] <word>...

Options:
  --sep=TEXT  指定分隔符
"""

import sys
from pathlib import Path


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import DocoptExit, docopt

    cases = [
        [],
        [""],
        ["--", "-v", "中文 & *"],
        ["red", "--sep"],
    ]
    for argv in cases:
        print("argv =", argv)
        try:
            print(docopt(__doc__, argv=argv))
        except DocoptExit as error:
            # 仅捕获参数错误，让后续示例继续运行。
            print("DocoptExit:", error)

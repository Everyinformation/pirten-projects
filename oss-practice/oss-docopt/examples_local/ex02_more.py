"""Usage: ex02_more.py [--sep=TEXT] <word>...

Options:
  -s --sep=TEXT  单词之间的分隔符 [default: ,]
"""

import sys
from pathlib import Path


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    for argv in (["red", "blue"], ["-s", "/", "red", "green", "blue"]):
        args = docopt(__doc__, argv=argv)
        print(args)
        print(args["--sep"].join(args["<word>"]))

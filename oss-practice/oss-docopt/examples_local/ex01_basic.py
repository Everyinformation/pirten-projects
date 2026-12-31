"""Usage: ex01_basic.py [--verbose] [<file>]

Options:
  -v --verbose  显示详细信息
"""

import sys
from pathlib import Path


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    args = docopt(__doc__)
    print(args)

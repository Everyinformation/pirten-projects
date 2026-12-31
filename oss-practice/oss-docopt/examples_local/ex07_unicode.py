"""解析中文收藏命令，仅打印结果。无参数时使用内置示例。

Usage:
  ex07_unicode.py 收藏 <标题> [--标签=<名称>...]
  ex07_unicode.py (-h | --help)

Options:
  -t --标签=<名称>  为标题添加标签，可重复指定
  -h --help         显示帮助
"""

import sys
from pathlib import Path


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    argv = sys.argv[1:] or ["收藏", "月光下的 Café ☕", "--标签=随笔", "-t", "中文 阅读"]
    print(docopt(__doc__, argv=argv))

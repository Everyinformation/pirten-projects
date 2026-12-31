"""演示主程序如何保留子命令的参数。仅展示解析结果，不执行子命令。

Usage:
  ex06_options.py [--verbose] <command> [<arg>...]
  ex06_options.py --help

Options:
  -v --verbose  显示详细信息
  -h --help     显示帮助
"""

import sys
from pathlib import Path


def show_dispatch(args):
    print("主程序 --verbose =", args["--verbose"])
    print("转发给", args["<command>"], args["<arg>"])


if __name__ == "__main__":
    # 优先使用项目根目录中的 docopt.py。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from docopt import docopt

    argv = ["build", "--verbose", "demo.txt"]
    for options_first in (False, True):
        args = docopt(__doc__, argv=argv, options_first=options_first)
        print(f"options_first={options_first}")
        show_dispatch(args)

    # 让主程序自行处理帮助请求，并继续运行。
    args = docopt(__doc__, argv=["-h"], help=False)
    if args["--help"]:
        print("自定义帮助：请在子命令前指定主程序选项。")

    # 子命令后的 --help 保留为普通参数，不触发主程序的自动帮助。
    args = docopt(__doc__, argv=["-v", "build", "--help"], options_first=True)
    show_dispatch(args)

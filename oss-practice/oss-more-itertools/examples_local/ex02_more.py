"""比较滑动窗口的步长和末尾填充值。"""

import sys
from pathlib import Path


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import windowed

    readings = [10, 12, 15, 14, 16]
    print('默认步长', list(windowed(readings, n=4)))
    print('步长为 2', list(windowed(readings, n=4, step=2)))

    windows = windowed(readings, n=4, step=2, fillvalue='-')
    print('步长为 2，用 - 补齐', list(windows))


if __name__ == '__main__':
    main()

"""用同一组读数演示分批、展平和滑动窗口。"""

import sys
from pathlib import Path


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import chunked, flatten, windowed

    readings = [10, 12, 15, 14, 16]
    batches = list(chunked(readings, 3))
    print('chunked', batches)
    print('flatten', list(flatten(batches)))
    print('windowed', list(windowed(readings, 3)))


if __name__ == '__main__':
    main()

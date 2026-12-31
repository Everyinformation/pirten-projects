"""观察空输入、特殊字符、末批不足和无效步长的处理方式。"""

import sys
from pathlib import Path


def main():
    # 优先导入本项目根目录下的 more_itertools。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from more_itertools import chunked, windowed

    print('chunked 空输入', list(chunked([], 4)))
    print('windowed 空输入', list(windowed([], 4, fillvalue='-')))

    text = '雨\n☀'
    print('chunked 短文本', list(chunked(text, 4)))
    print('windowed 短文本', list(windowed(text, 4, fillvalue='-')))

    batches = chunked([10, 12, 15, 14, 16], 3, strict=True)
    print('严格模式首批', next(batches))
    try:
        next(batches)
    except ValueError as exc:
        print('严格模式末批', type(exc).__name__, exc)

    try:
        list(windowed([10, 12, 15], 2, step=0))
    except ValueError as exc:
        print('步长为 0', type(exc).__name__, exc)


if __name__ == '__main__':
    main()

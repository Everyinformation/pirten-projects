"""按字符串长度排序，并用 irange_key 控制查询边界和遍历方向。"""

import sys
from pathlib import Path

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedList


def main():
    words = SortedList(['tree', 'a', 'sun', 'go', 'cloud', 'sky'], key=len)
    print('按长度排序', list(words))

    # 查询边界直接使用长度，默认包含两端。
    closed = list(words.irange_key(2, 4))
    print('长度在 [2, 4] 内', closed)

    # 包含长度 2，排除长度 4，再逆序遍历匹配的单词。
    backward = list(words.irange_key(2, 4, inclusive=(True, False), reverse=True))
    print('长度在 [2, 4) 内，逆序', backward)

    assert closed == ['go', 'sun', 'sky', 'tree']
    assert backward == ['sky', 'sun', 'go']


if __name__ == '__main__':
    main()

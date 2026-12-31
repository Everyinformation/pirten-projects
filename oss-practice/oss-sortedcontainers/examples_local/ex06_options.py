"""演示 SortedDict 的位置参数、负索引和逆序切片。"""

import sys
from pathlib import Path

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedDict


def main():
    # 批次号是字符串。把 int 作为首个位置参数，按数值排序并保留原键。
    stock = SortedDict(int, {'10': 40, '2': 15, '1': 30, '12': 25, '3': 50})
    print('按批次号数值排序', list(stock))
    assert list(stock) == ['1', '2', '3', '10', '12']

    # 先取末尾三个键，再把这三个键倒序输出。
    latest = list(stock.islice(start=-3, reverse=True))
    print('批次号最大的三批', latest)
    assert latest == ['12', '10', '3']

    # index=-2 指排序后的倒数第二项。
    removed = stock.popitem(index=-2)
    print('移出的批次及数量', removed)
    print('剩余批次', list(stock))
    assert removed == ('10', 40)
    assert list(stock) == ['1', '2', '3', '12']


if __name__ == '__main__':
    main()

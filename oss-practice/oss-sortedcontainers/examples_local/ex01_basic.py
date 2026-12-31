"""演示有序列表、有序字典和有序集合的基本用法。"""

import sys
from pathlib import Path

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedDict, SortedList, SortedSet


def main():
    values = [4, 1, 3, 1]

    numbers = SortedList(values)
    numbers.add(2)
    print(numbers)
    print('1 出现的次数为', numbers.count(1))

    prices = SortedDict({'c': 10, 'a': 30})
    prices['b'] = 20
    print(prices)
    print('按键排序的第一项为', prices.peekitem(0))

    unique = SortedSet(values)
    unique.add(2)
    print(unique)
    print('集合中的最大值为', unique[-1])


if __name__ == '__main__':
    main()

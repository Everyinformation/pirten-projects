"""验证空容器、重复值、缺失元素和不可比较的输入。"""

import sys
from pathlib import Path

# 优先加载本项目 src 目录中的 sortedcontainers。
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from sortedcontainers import SortedDict, SortedList, SortedSet


def expect_error(label, expected, operation, *args):
    """只捕获预期异常，操作意外成功时也让示例失败。"""
    try:
        operation(*args)
    except expected as error:
        print(label, type(error).__name__)
    else:
        raise AssertionError(f'{label} 应抛出 {expected.__name__}')


def main():
    numbers = SortedList([])
    matches = list(numbers.irange(1, 3))
    assert matches == []
    print('空列表的范围查询结果', matches)
    expect_error('空列表 pop()', IndexError, numbers.pop)

    mapping = SortedDict()
    expect_error('空字典 peekitem()', IndexError, mapping.peekitem)
    expect_error('空字典 popitem()', KeyError, mapping.popitem)

    # 左右插入位置恰好框住所有等于 2 的元素。
    numbers.update([2, 1, 2, 3, 2])
    left = numbers.bisect_left(2)
    right = numbers.bisect_right(2)
    assert (left, right) == (1, 4)
    assert numbers[left:right] == [2, 2, 2]
    print(f'索引区间 [{left}, {right}) 内的元素', numbers[left:right])

    unique = SortedSet(numbers)
    unique.discard(9)
    assert list(unique) == [1, 2, 3]
    print('集合 discard(9) 后', list(unique))
    expect_error('集合 remove(9)', KeyError, unique.remove, 9)
    expect_error('列表 remove(9)', ValueError, numbers.remove, 9)
    expect_error('整数列表加入字符串', TypeError, numbers.add, '2')


if __name__ == '__main__':
    main()

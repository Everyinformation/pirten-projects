"""用 Funcy 筛选偶数，再把每个偶数翻倍后加一。"""

import sys
from operator import mul
from pathlib import Path


def main():
    # 直接运行脚本时，优先从项目根目录加载本地源码。
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from funcy import compose, even, inc, lfilter, lmap, partial

    numbers = [1, 2, 3, 4, 5, 6]
    evens = lfilter(even, numbers)
    double = partial(mul, 2)
    double_then_inc = compose(inc, double)  # 从右向左执行，先翻倍，再加一。

    print("原始列表", numbers)
    print("筛选偶数", evens)
    print("偶数翻倍", lmap(double, evens))
    print("翻倍再加一", lmap(double_then_inc, evens))


if __name__ == "__main__":
    main()
